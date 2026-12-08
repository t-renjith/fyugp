#!/usr/bin/env python3
"""
Semester 2 MDC Course Allotment Engine (with 11-Category Reservation)
=====================================================================
Uses Plus Two 'Marks' and 'Category' matched from Sem 1.
Runs the merit + category reservation + de-reservation iterative loop
across Preferences for MDC [Pref 1..5].
"""

import csv
import os

SEM2_DIR = os.path.dirname(os.path.abspath(__file__))
CAPACITY_CSV = os.path.join(SEM2_DIR, 'capacity.csv')
PREFS_CSV = os.path.join(SEM2_DIR, 'Preferences.csv')
RESULTS_CSV = os.path.join(SEM2_DIR, 'allotment_results.csv')
SUMMARY_CSV = os.path.join(SEM2_DIR, 'allotment_summary.csv')

CATEGORIES = [
    'General', 'PWD', 'SC', 'ST', 'EWS',
    'SEBC EZ', 'SEBC MUSLIM', 'OBH', 'KLM', 'OBX', 'SEBC LC'
]


def load_courses():
    courses = {}
    with open(CAPACITY_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            code = r['Code'].strip()
            total_cap = int(r['Total Capacity'].strip())
            buckets = {
                cat: {'capacity': int(r.get(cat, 0) or 0), 'allocated': []}
                for cat in CATEGORIES
            }
            courses[code] = {
                'dept': r['Department'].strip(),
                'code': code,
                'course': r['Course'].strip(),
                'total_capacity': total_cap,
                'buckets': buckets,
            }
    return courses


def load_students():
    students = []
    with open(PREFS_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        for idx, r in enumerate(csv.DictReader(f)):
            try:
                marks = float(r.get('Marks', 0) or 0)
            except ValueError:
                marks = 0.0
            students.append({
                'orig_idx': idx,
                'adm': r['Admission Number'].strip(),
                'name': r['Name'].strip(),
                'dept': r['Department'].strip(),
                'marks_str': r.get('Marks', '0').strip(),
                'marks': marks,
                'category': r.get('Category', 'General').strip() or 'General',
                'prefs': [r[f'Preferences for MDC [Pref {i}]'].strip() for i in range(1, 6)],
                'allotted': {
                    'code': 'Not Allotted',
                    'pref_num': 999,
                    'category': 'N/A',
                },
            })
    return students


def release_seat(student, courses):
    curr_code = student['allotted']['code']
    curr_cat = student['allotted']['category']
    if curr_code != 'Not Allotted' and curr_code in courses:
        alloc_list = courses[curr_code]['buckets'][curr_cat]['allocated']
        if student in alloc_list:
            alloc_list.remove(student)


def main():
    courses = load_courses()
    students = load_students()
    sorted_students = sorted(students, key=lambda s: (-s['marks'], s['orig_idx']))

    while True:
        changed = False
        for s in sorted_students:
            curr_p = s['allotted']['pref_num']
            for pref_idx, pref_code in enumerate(s['prefs'], start=1):
                if pref_idx >= curr_p:
                    break
                if not pref_code or pref_code not in courses:
                    continue

                cinfo = courses[pref_code]
                b = cinfo['buckets']
                if sum(len(bk['allocated']) for bk in b.values()) >= cinfo['total_capacity']:
                    continue

                if len(b['General']['allocated']) < b['General']['capacity']:
                    release_seat(s, courses)
                    b['General']['allocated'].append(s)
                    s['allotted'] = {'code': pref_code, 'pref_num': pref_idx, 'category': 'General'}
                    changed = True
                    break

                scat = s['category']
                if scat in b and scat != 'General' and len(b[scat]['allocated']) < b[scat]['capacity']:
                    release_seat(s, courses)
                    b[scat]['allocated'].append(s)
                    s['allotted'] = {'code': pref_code, 'pref_num': pref_idx, 'category': scat}
                    changed = True
                    break

        # Category de-reservation: convert vacant category seats to General
        cap_changed = False
        for cinfo in courses.values():
            b = cinfo['buckets']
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

    # Write allotment_results.csv
    res_fields = [
        'Admission Number', 'Name', 'Department', 'Marks', 'Category',
        'MDC Allotted Code', 'Allotted Category', 'Pref'
    ]
    with open(RESULTS_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=res_fields)
        writer.writeheader()
        for s in sorted_students:
            writer.writerow({
                'Admission Number': s['adm'],
                'Name': s['name'],
                'Department': s['dept'],
                'Marks': s['marks_str'],
                'Category': s['category'],
                'MDC Allotted Code': s['allotted']['code'],
                'Allotted Category': s['allotted']['category'],
                'Pref': f"Pref {s['allotted']['pref_num']}" if s['allotted']['code'] != 'Not Allotted' else 'N/A',
            })

    # Write allotment_summary.csv
    sum_fields = ['Department', 'Course', 'Code', 'Total Capacity', 'Allocated', 'Remaining']
    with open(SUMMARY_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=sum_fields)
        writer.writeheader()
        for c in sorted(courses.values(), key=lambda x: (x['dept'], x['code'])):
            alloc = sum(len(bk['allocated']) for bk in c['buckets'].values())
            writer.writerow({
                'Department': c['dept'],
                'Course': c['course'],
                'Code': c['code'],
                'Total Capacity': c['total_capacity'],
                'Allocated': alloc,
                'Remaining': c['total_capacity'] - alloc,
            })

    allotted_cnt = sum(1 for s in students if s['allotted']['code'] != 'Not Allotted')
    unallotted_cnt = len(students) - allotted_cnt
    print(f"Sem 2 Allotment completed for {len(students)} students:")
    print(f"  Allotted: {allotted_cnt}, Not Allotted: {unallotted_cnt}")
    print(f"Results: {RESULTS_CSV}")
    print(f"Summary: {SUMMARY_CSV}")


if __name__ == '__main__':
    main()
