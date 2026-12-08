import csv
import os
import sys

CATEGORIES = ['General', 'PWD', 'SC', 'ST', 'EWS', 'SEBC EZ', 'SEBC MUSLIM', 'OBH', 'KLM', 'OBX', 'SEBC LC']

def get_col_val(row, *possible_keys, default=''):
    for k in possible_keys:
        if k in row and row[k]:
            return row[k].strip()
    return default

def load_course_capacities(filename):
    courses = {}
    if not os.path.exists(filename):
        print(f"Error: {filename} not found.")
        return None
    with open(filename, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for line_num, row in enumerate(reader, start=2):
            row = {k.strip(): v.strip() for k, v in row.items() if k is not None}
            if not all(k in row for k in ('Department', 'Code', 'Course', 'Type', 'Total Capacity')):
                continue
            code = row['Code']
            try:
                total_capacity = int(row['Total Capacity'])
            except ValueError:
                total_capacity = 0
            
            buckets = {}
            for cat in CATEGORIES:
                try:
                    cap = int(row.get(cat, 0))
                except ValueError:
                    cap = 0
                buckets[cat] = {'capacity': cap, 'allocated': []}
            
            courses[code] = {
                'dept': row['Department'],
                'course': row['Course'],
                'type': row['Type'],
                'total_capacity': total_capacity,
                'buckets': buckets
            }
    return courses

def load_first_allotment(filename):
    first_allot = {}
    if not os.path.exists(filename):
        return first_allot
    with open(filename, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            row = {k.strip(): v.strip() for k, v in row.items() if k is not None}
            adm = row.get('Admission Number', '')
            if not adm:
                continue
            first_allot[adm] = {
                'MDC': row.get('MDC Allotted Code', 'Not Allotted'),
                'MDC_cat': row.get('MDC Allotted Category', 'N/A'),
                'Minor 1': row.get('Minor 1 Allotted Code', 'Not Allotted'),
                'Minor 1_cat': row.get('Minor 1 Allotted Category', 'N/A'),
                'Minor 2': row.get('Minor 2 Allotted Code', 'Not Allotted'),
                'Minor 2_cat': row.get('Minor 2 Allotted Category', 'N/A')
            }
    return first_allot

def load_student_preferences(filename):
    students_dict = {}
    if not os.path.exists(filename):
        print(f"Error: {filename} not found.")
        return None
    with open(filename, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            row = {k.strip(): v.strip() for k, v in row.items() if k is not None}
            adm = get_col_val(row, 'Admission Number')
            name = get_col_val(row, 'Name', 'Name (Full name in block letters)')
            dept = get_col_val(row, 'Dept', 'Department')
            if not adm or not name:
                continue
            
            marks_str = get_col_val(row, 'Marks', 'Higher Secondary Final Score(Total marks out of 1200)', 'Higher Secondary Final Score (Total marks out of 1200)')
            try:
                marks = float(marks_str)
            except ValueError:
                marks = 0.0
                
            category = get_col_val(row, 'Category')
            
            mdc_p1 = get_col_val(row, 'MDC [P1]', 'MDC [Preference 1]')
            mdc_p2 = get_col_val(row, 'MDC [P2]', 'MDC [Preference 2]')
            mdc_p3 = get_col_val(row, 'MDC [P3]', 'MDC [Preference 3]')
            
            m1_p1 = get_col_val(row, 'Minor 1 [P1]', 'Minor 1 [Preference 1]')
            m1_p2 = get_col_val(row, 'Minor 1 [P2]', 'Minor 1 [Preference 2]')
            m1_p3 = get_col_val(row, 'Minor 1 [P3]', 'Minor 1 [Preference 3]')
            
            m2_p1 = get_col_val(row, 'Minor 2 [P1]', 'Minor 2 [Preference 1]')
            m2_p2 = get_col_val(row, 'Minor 2 [P2]', 'Minor 2 [Preference 2]')
            m2_p3 = get_col_val(row, 'Minor 2 [P3]', 'Minor 2 [Preference 3]')
            
            students_dict[adm] = {
                'admission_number': adm,
                'name': name,
                'dept': dept,
                'marks': marks,
                'category': category,
                'prefs': {
                    'MDC': [mdc_p1, mdc_p2, mdc_p3],
                    'Minor 1': [m1_p1, m1_p2, m1_p3],
                    'Minor 2': [m2_p1, m2_p2, m2_p3]
                },
                'allotted': {
                    'MDC': {'code': None, 'name': None, 'pref_num': 999, 'is_alt': False, 'pref_display': 'N/A', 'allotted_category': None},
                    'Minor 1': {'code': None, 'name': None, 'pref_num': 999, 'is_alt': False, 'pref_display': 'N/A', 'allotted_category': None},
                    'Minor 2': {'code': None, 'name': None, 'pref_num': 999, 'is_alt': False, 'pref_display': 'N/A', 'allotted_category': None}
                }
            }
    return list(students_dict.values())

def release_seat(student, ctype, courses):
    old_info = student['allotted'][ctype]
    old_code = old_info['code']
    old_cat = old_info['allotted_category']
    if old_code and old_code != 'Not Allotted' and old_code in courses:
        bucket = courses[old_code]['buckets'][old_cat]['allocated']
        if student in bucket:
            bucket.remove(student)

def is_better_rank(cand_p, cand_is_alt, curr_p, curr_is_alt):
    if cand_p < curr_p:
        return True
    if cand_p == curr_p and not cand_is_alt and curr_is_alt:
        return True
    return False

def run_allotment(students, courses, first_allotment=None):
    sorted_students = sorted(students, key=lambda x: (-x['marks'], x['admission_number']))
    course_types = ['MDC', 'Minor 1', 'Minor 2']

    # Pre-build lookup for sibling courses: code -> list of other courses with same (Department, Type)
    code_to_siblings = {}
    for code, cinfo in courses.items():
        cdept = cinfo['dept'].strip()
        ctype = cinfo['type'].strip()
        sibs = [c for c, ci in courses.items() if ci['dept'].strip() == cdept and ci['type'].strip() == ctype and c != code]
        code_to_siblings[code] = sibs

    if first_allotment:
        # Second Allotment Mode: Pre-allocate retained 1st allotment seats (Option A)
        retained_count = 0
        for s in sorted_students:
            adm = s['admission_number']
            if adm in first_allotment:
                fa = first_allotment[adm]
                for ctype in course_types:
                    prev_code = fa.get(ctype, 'Not Allotted')
                    prev_cat = fa.get(ctype + '_cat', 'N/A')
                    if prev_code and prev_code != 'Not Allotted' and prev_code in courses:
                        user_prefs = s['prefs'][ctype]
                        if prev_code in user_prefs:
                            pref_idx = user_prefs.index(prev_code) + 1
                            cat_to_use = prev_cat if prev_cat in courses[prev_code]['buckets'] else 'General'
                            courses[prev_code]['buckets'][cat_to_use]['allocated'].append(s)
                            s['allotted'][ctype] = {
                                'code': prev_code,
                                'name': courses[prev_code]['course'],
                                'pref_num': pref_idx,
                                'is_alt': False,
                                'pref_display': str(pref_idx),
                                'allotted_category': cat_to_use
                            }
                            retained_count += 1
        print(f"Pre-allocated {retained_count} 1st allotment seat instances.")

    # Iterative Allocation / Upgrade Loop with Same-Dept Same-Type Fallback
    iteration = 0
    while True:
        iteration += 1
        changed = False
        
        for s in sorted_students:
            for ctype in course_types:
                curr_p = s['allotted'][ctype]['pref_num']
                curr_is_alt = s['allotted'][ctype]['is_alt']
                
                for pref_idx in range(1, 4):
                    pref_code = s['prefs'][ctype][pref_idx - 1]
                    if not pref_code or pref_code not in courses:
                        continue
                    
                    # 1. Primary requested course check
                    cinfo = courses[pref_code]
                    b = cinfo['buckets']
                    allocated_primary = False

                    if is_better_rank(pref_idx, False, curr_p, curr_is_alt):
                        # Strict Capacity Check: Ensure course total physical capacity is not exceeded
                        if sum(len(bk['allocated']) for bk in b.values()) < cinfo['total_capacity']:
                            if len(b['General']['allocated']) < b['General']['capacity']:
                                release_seat(s, ctype, courses)
                                b['General']['allocated'].append(s)
                                s['allotted'][ctype] = {
                                    'code': pref_code,
                                    'name': cinfo['course'],
                                    'pref_num': pref_idx,
                                    'is_alt': False,
                                    'pref_display': str(pref_idx),
                                    'allotted_category': 'General'
                                }
                                changed = True
                                allocated_primary = True
                                break
                            
                            scat = s['category']
                            if scat in b and scat != 'General':
                                if len(b[scat]['allocated']) < b[scat]['capacity']:
                                    release_seat(s, ctype, courses)
                                    b[scat]['allocated'].append(s)
                                    s['allotted'][ctype] = {
                                        'code': pref_code,
                                        'name': cinfo['course'],
                                        'pref_num': pref_idx,
                                        'is_alt': False,
                                        'pref_display': str(pref_idx),
                                        'allotted_category': scat
                                    }
                                    changed = True
                                    allocated_primary = True
                                    break
                                    
                    if allocated_primary:
                        break

                    # 2. Alternate Sibling Course Check (Same Department & Same Type)
                    allocated_alt = False
                    if is_better_rank(pref_idx, True, curr_p, curr_is_alt):
                        sibs = code_to_siblings.get(pref_code, [])
                        for alt_code in sibs:
                            alt_info = courses[alt_code]
                            ab = alt_info['buckets']
                            if sum(len(bk['allocated']) for bk in ab.values()) < alt_info['total_capacity']:
                                if len(ab['General']['allocated']) < ab['General']['capacity']:
                                    release_seat(s, ctype, courses)
                                    ab['General']['allocated'].append(s)
                                    s['allotted'][ctype] = {
                                        'code': alt_code,
                                        'name': alt_info['course'],
                                        'pref_num': pref_idx,
                                        'is_alt': True,
                                        'pref_display': f"{pref_idx} (Alt)",
                                        'allotted_category': 'General'
                                    }
                                    changed = True
                                    allocated_alt = True
                                    break
                                
                                scat = s['category']
                                if scat in ab and scat != 'General':
                                    if len(ab[scat]['allocated']) < ab[scat]['capacity']:
                                        release_seat(s, ctype, courses)
                                        ab[scat]['allocated'].append(s)
                                        s['allotted'][ctype] = {
                                            'code': alt_code,
                                            'name': alt_info['course'],
                                            'pref_num': pref_idx,
                                            'is_alt': True,
                                            'pref_display': f"{pref_idx} (Alt)",
                                            'allotted_category': scat
                                        }
                                        changed = True
                                        allocated_alt = True
                                        break
                                        
                    if allocated_alt:
                        break

        # Category de-reservation: convert vacant category seats to General capacity
        cap_changed = False
        for code, info in courses.items():
            b = info['buckets']
            for cat, bucket in b.items():
                if cat == 'General':
                    continue
                vacant = bucket['capacity'] - len(bucket['allocated'])
                if vacant > 0:
                    b['General']['capacity'] += vacant
                    bucket['capacity'] -= vacant
                    cap_changed = True

        if not changed and not cap_changed:
            break

    print(f"Allotment algorithm converged after {iteration} iterations.")

    # Cleanup for unallotted choices
    for s in sorted_students:
        for ctype in course_types:
            if s['allotted'][ctype]['code'] is None or s['allotted'][ctype]['pref_num'] == 999:
                s['allotted'][ctype] = {
                    'code': 'Not Allotted',
                    'name': 'Not Allotted',
                    'pref_num': 999,
                    'is_alt': False,
                    'pref_display': 'N/A',
                    'allotted_category': 'N/A'
                }

    return sorted_students

def write_results(filename, students):
    fieldnames = [
        'Admission Number', 'Name', 'Dept', 'Marks', 'Category',
        'MDC Allotted Code', 'MDC Preference', 'MDC Allotted Category',
        'Minor 1 Allotted Code', 'Minor 1 Preference', 'Minor 1 Allotted Category',
        'Minor 2 Allotted Code', 'Minor 2 Preference', 'Minor 2 Allotted Category'
    ]
    with open(filename, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for s in students:
            writer.writerow({
                'Admission Number': s['admission_number'],
                'Name': s['name'],
                'Dept': s['dept'],
                'Marks': s['marks'],
                'Category': s['category'],
                'MDC Allotted Code': s['allotted']['MDC']['code'],
                'MDC Preference': s['allotted']['MDC']['pref_display'],
                'MDC Allotted Category': s['allotted']['MDC']['allotted_category'],
                'Minor 1 Allotted Code': s['allotted']['Minor 1']['code'],
                'Minor 1 Preference': s['allotted']['Minor 1']['pref_display'],
                'Minor 1 Allotted Category': s['allotted']['Minor 1']['allotted_category'],
                'Minor 2 Allotted Code': s['allotted']['Minor 2']['code'],
                'Minor 2 Preference': s['allotted']['Minor 2']['pref_display'],
                'Minor 2 Allotted Category': s['allotted']['Minor 2']['allotted_category']
            })

def write_summary(filename, courses):
    fieldnames = ['Department', 'Course', 'Code', 'Type', 'Total Capacity', 'Total Allocated Seats', 'Remaining Seats'] + [f"{cat} Allocated" for cat in CATEGORIES]
    with open(filename, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for code, info in courses.items():
            total_allocated = sum(len(info['buckets'][cat]['allocated']) for cat in CATEGORIES)
            row = {
                'Department': info['dept'],
                'Course': info['course'],
                'Code': code,
                'Type': info['type'],
                'Total Capacity': info['total_capacity'],
                'Total Allocated Seats': total_allocated,
                'Remaining Seats': info['total_capacity'] - total_allocated
            }
            for cat in CATEGORIES:
                row[f"{cat} Allocated"] = len(info['buckets'][cat]['allocated'])
            writer.writerow(row)

def execute_allotment(target_dir):
    root_dir = os.path.dirname(os.path.abspath(__file__))
    sem1_dir = os.path.join(root_dir, 'SEM 1 Allotment')

    courses_file = os.path.join(target_dir, 'capacity.csv')
    if not os.path.exists(courses_file):
        courses_file = os.path.join(sem1_dir, 'capacity.csv')

    preferences_file = os.path.join(target_dir, 'Preferences 3.csv')
    if not os.path.exists(preferences_file):
        preferences_file = os.path.join(target_dir, 'Preferences 2.csv')
    if not os.path.exists(preferences_file):
        preferences_file = os.path.join(target_dir, 'preferences.csv')

    sec_dir = os.path.join(root_dir, 'Second allotment.')
    prev_allot_file = None
    if os.path.abspath(target_dir) != os.path.abspath(sem1_dir):
        if os.path.exists(os.path.join(sec_dir, 'allotment_results.csv')) and os.path.abspath(target_dir) != os.path.abspath(sec_dir):
            prev_allot_file = os.path.join(sec_dir, 'allotment_results.csv')
        elif os.path.exists(os.path.join(sem1_dir, 'allotment_results.csv')):
            prev_allot_file = os.path.join(sem1_dir, 'allotment_results.csv')

    first_allotment = None
    if prev_allot_file and os.path.exists(prev_allot_file):
        print(f"Preserving previous allotment seats from {prev_allot_file}...")
        first_allotment = load_first_allotment(prev_allot_file)

    results_file = os.path.join(target_dir, 'allotment_results.csv')
    summary_file = os.path.join(target_dir, 'allotment_summary.csv')

    print(f"--- Allotment Engine running for '{target_dir}' ---")
    print(f"Loading course capacities from {courses_file}...")
    courses = load_course_capacities(courses_file)

    print(f"Loading preferences from {preferences_file}...")
    students = load_student_preferences(preferences_file)

    if courses is None or students is None:
        print("Error: Could not load required input files.")
        return

    allocated_students = run_allotment(students, courses, first_allotment)

    print(f"Writing raw allotment results to {results_file}...")
    write_results(results_file, allocated_students)

    print(f"Writing raw allotment summary to {summary_file}...")
    write_summary(summary_file, courses)

    print(f"--- Allotment Calculation Completed for '{target_dir}' ---\n")

def main():
    target_dir = sys.argv[1] if len(sys.argv) > 1 else 'Second allotment.'
    execute_allotment(target_dir)

if __name__ == '__main__':
    main()
