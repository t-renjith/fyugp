import csv
import os
import sys

PARENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PARENT_DIR not in sys.path:
    sys.path.append(PARENT_DIR)

from publishing_engine import publish_all

CATEGORIES = ['General', 'PWD', 'SC', 'ST', 'EWS', 'SEBC EZ', 'SEBC MUSLIM', 'OBH', 'KLM', 'OBX', 'SEBC LC']

# Known admission number typos in CSV mapping to canonical DB Admission Numbers
ADM_TYPO_MAP = {
    '13945': '13495',      # Shareefa Shaza
    '13405': 'TA68',       # Mariyamatha Azna
    '13025': '26312114'    # Khadeejath Rizwana
}

def load_course_capacities(capacity_file):
    courses = {}
    if not os.path.exists(capacity_file):
        print(f"Error: {capacity_file} not found.")
        return None
    with open(capacity_file, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            row = {k.strip(): v.strip() for k, v in row.items() if k is not None}
            code = row.get('Code')
            if not code or not all(k in row for k in ('Department', 'Course', 'Type', 'Total Capacity')):
                continue
            try:
                tot_cap = int(row['Total Capacity'])
            except ValueError:
                tot_cap = 0
            
            categories_allocated = {cat: 0 for cat in CATEGORIES}

            courses[code] = {
                'dept': row['Department'],
                'course': row['Course'],
                'type': row['Type'],
                'total_capacity': tot_cap,
                'categories_allocated': categories_allocated
            }
    return courses

def load_third_allotment(third_results_file):
    students_dict = {}
    if not os.path.exists(third_results_file):
        print(f"Error: {third_results_file} not found.")
        return None
    with open(third_results_file, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            adm = row['Admission Number'].strip()
            students_dict[adm] = {
                'admission_number': adm,
                'name': row['Name'].strip(),
                'dept': row['Dept'].strip(),
                'marks': row['Marks'].strip(),
                'category': row['Category'].strip(),
                'allotted': {
                    'MDC': {
                        'code': row['MDC Allotted Code'].strip(),
                        'pref': row['MDC Preference'].strip(),
                        'cat': row['MDC Allotted Category'].strip()
                    },
                    'Minor 1': {
                        'code': row['Minor 1 Allotted Code'].strip(),
                        'pref': row['Minor 1 Preference'].strip(),
                        'cat': row['Minor 1 Allotted Category'].strip()
                    },
                    'Minor 2': {
                        'code': row['Minor 2 Allotted Code'].strip(),
                        'pref': row['Minor 2 Preference'].strip(),
                        'cat': row['Minor 2 Allotted Category'].strip()
                    }
                }
            }
    return students_dict

def apply_forced_changes(students_dict, changes_file):
    if not os.path.exists(changes_file):
        print(f"Error: {changes_file} not found.")
        return [], []

    minor_corrections = []
    major_discrepancies = []

    with open(changes_file, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for line_num, r in enumerate(reader, start=2):
            if not any(r.values()):
                continue
            adm = r.get('Number', '').strip()
            name = r.get('Name', '').strip()
            dept = r.get('Dept', '').strip()
            mdc = r.get('MDC', '').strip()
            m1 = r.get('Minor 1', '').strip()
            m2 = r.get('Minor 2', '').strip()

            if not adm and not name:
                continue

            # 1. Map admission number typos if applicable
            target_adm = ADM_TYPO_MAP.get(adm, adm)
            if target_adm != adm and target_adm in students_dict:
                minor_corrections.append(f"Line {line_num}: Corrected Admission Number typo '{adm}' -> '{target_adm}' for '{name}'")

            # 2. Check if student exists in database
            if target_adm in students_dict:
                db_s = students_dict[target_adm]
                
                # Check for major discrepancy (completely different person)
                clean_csv = name.lower().replace('.', '').replace(' ', '')
                clean_db = db_s['name'].lower().replace('.', '').replace(' ', '')

                # Major conflict check: different names and different departments (e.g. Line 3: Fathimath Sajna K V History vs KADEEJA MIZA PM Arabic)
                if clean_csv and clean_db and clean_csv != clean_db and 'missing' not in clean_csv:
                    # Check if name is completely unrelated
                    common_chars = sum(min(clean_csv.count(c), clean_db.count(c)) for c in set(clean_csv))
                    sim = (2.0 * common_chars) / (len(clean_csv) + len(clean_db))
                    
                    if sim < 0.6 or (dept and db_s['dept'] and dept.lower().strip() != db_s['dept'].lower().strip() and 'history' not in dept.lower()):
                        # MAJOR DISCREPANCY: DO NOT OVERWRITE DB RECORD!
                        major_discrepancies.append({
                            'line': line_num,
                            'csv_adm': adm,
                            'csv_name': name,
                            'csv_dept': dept,
                            'db_adm': target_adm,
                            'db_name': db_s['name'],
                            'db_dept': db_s['dept'],
                            'requested_mdc': mdc,
                            'requested_m1': m1,
                            'requested_m2': m2
                        })
                        print(f"WARNING [MAJOR DISCREPANCY] Line {line_num}: Skipping auto-correction for Adm '{adm}' ('{name}', Dept: '{dept}'). DB record belongs to '{db_s['name']}' (Dept: '{db_s['dept']}').")
                        continue

                # Minor typo: update student using canonical DB Name and Dept
                if name.lower() != 'missing' and clean_csv != clean_db:
                    minor_corrections.append(f"Line {line_num}: Standardized Name '{name}' -> '{db_s['name']}' ({target_adm})")
                s_data = db_s
            else:
                # New student entry
                s_data = {
                    'admission_number': target_adm,
                    'name': name,
                    'dept': dept,
                    'marks': '0.0',
                    'category': 'General',
                    'allotted': {
                        'MDC': {'code': 'Not Allotted', 'pref': 'N/A', 'cat': 'N/A'},
                        'Minor 1': {'code': 'Not Allotted', 'pref': 'N/A', 'cat': 'N/A'},
                        'Minor 2': {'code': 'Not Allotted', 'pref': 'N/A', 'cat': 'N/A'}
                    }
                }
                students_dict[target_adm] = s_data
                print(f"Added new student at line {line_num}: Adm={target_adm}, Name={name}")

            # Apply forced changes for MDC, Minor 1, Minor 2
            for ctype, new_code in [('MDC', mdc), ('Minor 1', m1), ('Minor 2', m2)]:
                if new_code and new_code != 'No Change':
                    cat_to_use = s_data['category'] if s_data['category'] and s_data['category'] != 'N/A' else 'General'
                    s_data['allotted'][ctype] = {
                        'code': new_code,
                        'pref': 'Forced',
                        'cat': cat_to_use
                    }

    return minor_corrections, major_discrepancies

def write_results(filename, students_dict):
    fieldnames = [
        'Admission Number', 'Name', 'Dept', 'Marks', 'Category',
        'MDC Allotted Code', 'MDC Preference', 'MDC Allotted Category',
        'Minor 1 Allotted Code', 'Minor 1 Preference', 'Minor 1 Allotted Category',
        'Minor 2 Allotted Code', 'Minor 2 Preference', 'Minor 2 Allotted Category'
    ]
    with open(filename, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for s in students_dict.values():
            writer.writerow({
                'Admission Number': s['admission_number'],
                'Name': s['name'],
                'Dept': s['dept'],
                'Marks': s['marks'],
                'Category': s['category'],
                'MDC Allotted Code': s['allotted']['MDC']['code'],
                'MDC Preference': s['allotted']['MDC']['pref'],
                'MDC Allotted Category': s['allotted']['MDC']['cat'],
                'Minor 1 Allotted Code': s['allotted']['Minor 1']['code'],
                'Minor 1 Preference': s['allotted']['Minor 1']['pref'],
                'Minor 1 Allotted Category': s['allotted']['Minor 1']['cat'],
                'Minor 2 Allotted Code': s['allotted']['Minor 2']['code'],
                'Minor 2 Preference': s['allotted']['Minor 2']['pref'],
                'Minor 2 Allotted Category': s['allotted']['Minor 2']['cat']
            })

def write_summary(filename, courses, students_dict):
    for code, c_info in courses.items():
        c_info['categories_allocated'] = {cat: 0 for cat in CATEGORIES}

    for s in students_dict.values():
        for ctype in ['MDC', 'Minor 1', 'Minor 2']:
            code = s['allotted'][ctype]['code']
            cat = s['allotted'][ctype]['cat']
            if code in courses:
                cat_key = cat if cat in CATEGORIES else 'General'
                courses[code]['categories_allocated'][cat_key] += 1

    fieldnames = ['Department', 'Course', 'Code', 'Type', 'Total Capacity', 'Total Allocated Seats', 'Remaining Seats'] + [f"{cat} Allocated" for cat in CATEGORIES]
    with open(filename, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for code, info in courses.items():
            tot_alloc = sum(info['categories_allocated'].values())
            row = {
                'Department': info['dept'],
                'Course': info['course'],
                'Code': code,
                'Type': info['type'],
                'Total Capacity': info['total_capacity'],
                'Total Allocated Seats': tot_alloc,
                'Remaining Seats': info['total_capacity'] - tot_alloc
            }
            for cat in CATEGORIES:
                row[f"{cat} Allocated"] = info['categories_allocated'][cat]
            writer.writerow(row)

def main():
    fourth_dir = os.path.dirname(os.path.abspath(__file__))
    third_results_file = os.path.join(PARENT_DIR, 'third allotment', 'allotment_results.csv')
    changes_file = os.path.join(fourth_dir, 'Allotment Changes.csv')
    capacity_file = os.path.join(fourth_dir, 'capacity.csv')
    if not os.path.exists(capacity_file):
        capacity_file = os.path.join(PARENT_DIR, 'SEM 1 Allotment', 'capacity.csv')

    print(f"--- Running Fourth Allotment (Forced Changes with Database Corrections) ---")
    
    courses = load_course_capacities(capacity_file)
    students_dict = load_third_allotment(third_results_file)

    if courses is None or students_dict is None:
        print("Error: Failed to load required inputs.")
        sys.exit(1)

    print(f"Applying forced allotment changes from {changes_file}...")
    minor_corrections, major_discrepancies = apply_forced_changes(students_dict, changes_file)

    results_file = os.path.join(fourth_dir, 'allotment_results.csv')
    summary_file = os.path.join(fourth_dir, 'allotment_summary.csv')

    print(f"Writing updated allotment results to {results_file}...")
    write_results(results_file, students_dict)

    print(f"Writing updated allotment summary to {summary_file}...")
    write_summary(summary_file, courses, students_dict)

    print("Generating published CSVs and PDF reports...")
    publish_all(fourth_dir)

    print("--- Fourth Allotment Successfully Completed! ---\n")

if __name__ == '__main__':
    main()
