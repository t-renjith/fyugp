#!/usr/bin/env python3
"""
Semester 4 Course Allotment Engine (VAC1, VAC2, SEC)
====================================================
Criteria: Pure merit based on 'Sem 2 Marks' (descending).
- Deduplicates repeat submissions by Register Number (keeps latest).
- Allocates VAC1, VAC2, and SEC independently across Preferences 1..5.
- Exports 'allotment_results.csv' and 'allotment_summary.csv'.
"""

import csv
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COURSES_CSV = os.path.join(BASE_DIR, 'courses.csv')
PREFERENCES_CSV = os.path.join(BASE_DIR, 'preferences.csv')
RESULTS_CSV = os.path.join(BASE_DIR, 'allotment_results.csv')
SUMMARY_CSV = os.path.join(BASE_DIR, 'allotment_summary.csv')


def normalize_reg(raw_reg):
    """Normalizes register number for deduplication."""
    reg = re.sub(r'[^A-Z0-9]', '', str(raw_reg).strip().upper())
    reg = re.sub(r'^GK26', 'GK25', reg)
    reg = re.sub(r'([A-Z]+)O+(\d+)', lambda m: m.group(1) + '0' * (len(m.group(0)) - len(m.group(1)) - len(m.group(2))) + m.group(2), reg)
    return reg


def parse_marks(val):
    try:
        return float(str(val).strip())
    except ValueError:
        return 0.0


def load_courses(path):
    courses = {}
    with open(path, mode='r', encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            code = row['Course Code'].strip()
            ctype = re.sub(r'\s+', '', row['Course Type'].strip().upper())
            courses[code] = {
                'dept': row['Dept'].strip(),
                'code': code,
                'name': row['Course Name'].strip(),
                'type': ctype,
                'capacity': int(row['Capacity'].strip()),
                'allocated': 0,
            }
    return courses


def load_deduped_students(path):
    """Loads preferences and keeps the latest submission per normalized Register Number."""
    by_reg = {}
    order = []
    with open(path, mode='r', encoding='utf-8-sig', newline='') as f:
        for idx, row in enumerate(csv.DictReader(f)):
            reg_key = normalize_reg(row.get('Register Number', '')) or f'ROW_{idx}'
            if reg_key not in by_reg:
                order.append(reg_key)
            by_reg[reg_key] = {
                'orig_idx': idx,
                'name': row['Name'].strip(),
                'reg': row['Register Number'].strip(),
                'dept': row['Department'].strip(),
                'marks_str': row.get('Sem 2 SGPA', '').strip(),
                'marks': parse_marks(row.get('Sem 2 SGPA', '')),
                'vac1_prefs': [row[f'Preferences for VAC1 [Pref {i}]'].strip() for i in range(1, 6)],
                'vac2_prefs': [row[f'Preferences for VAC 2 [Pref {i}]'].strip() for i in range(1, 6)],
                'sec_prefs': [row[f'Preferences for SEC [Pref {i}]'].strip() for i in range(1, 6)],
            }
    return [by_reg[k] for k in order]


def allot_slot(prefs, courses):
    for pref_num, code in enumerate(prefs, start=1):
        if code and code in courses and courses[code]['allocated'] < courses[code]['capacity']:
            courses[code]['allocated'] += 1
            return code, courses[code]['name'], courses[code]['dept'], f'Pref {pref_num}'
    return 'Not Allotted', '', '', 'N/A'


def main():
    courses = load_courses(COURSES_CSV)
    students = load_deduped_students(PREFERENCES_CSV)

    # Sort strictly by Sem 2 Marks descending (stable tie-break by original order)
    students.sort(key=lambda s: (-s['marks'], s['orig_idx']))

    results = []
    stats = {'VAC1': [0, 0], 'VAC2': [0, 0], 'SEC': [0, 0]}

    for s in students:
        v1_code, v1_name, v1_dept, v1_pref = allot_slot(s['vac1_prefs'], courses)
        v2_code, v2_name, v2_dept, v2_pref = allot_slot(s['vac2_prefs'], courses)
        sec_code, sec_name, sec_dept, sec_pref = allot_slot(s['sec_prefs'], courses)

        stats['VAC1'][0 if v1_code != 'Not Allotted' else 1] += 1
        stats['VAC2'][0 if v2_code != 'Not Allotted' else 1] += 1
        stats['SEC'][0 if sec_code != 'Not Allotted' else 1] += 1

        results.append({
            'Register Number': s['reg'],
            'Name': s['name'],
            'Department': s['dept'],
            'Sem 2 SGPA': s['marks_str'],
            'VAC1 Allotted Code': v1_code,
            'VAC1 Offering Dept': v1_dept,
            'VAC1 Pref': v1_pref,
            'VAC2 Allotted Code': v2_code,
            'VAC2 Offering Dept': v2_dept,
            'VAC2 Pref': v2_pref,
            'SEC Allotted Code': sec_code,
            'SEC Offering Dept': sec_dept,
            'SEC Pref': sec_pref,
        })

    result_fields = list(results[0].keys()) if results else []
    with open(RESULTS_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=result_fields)
        writer.writeheader()
        writer.writerows(results)

    summary_rows = []
    for c in sorted(courses.values(), key=lambda x: (x['type'], x['dept'], x['code'])):
        summary_rows.append({
            'Dept': c['dept'],
            'Course Code': c['code'],
            'Course Name': c['name'],
            'Course Type': c['type'],
            'Capacity': c['capacity'],
            'Allocated': c['allocated'],
            'Remaining': c['capacity'] - c['allocated'],
        })

    with open(SUMMARY_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['Dept', 'Course Code', 'Course Name', 'Course Type', 'Capacity', 'Allocated', 'Remaining'])
        writer.writeheader()
        writer.writerows(summary_rows)

    print(f"Allotment completed for {len(students)} unique students.")
    for slot, (allotted, unallotted) in stats.items():
        print(f"  {slot}: {allotted} allotted, {unallotted} not allotted")
    print(f"Results written to: {RESULTS_CSV}")
    print(f"Summary written to: {SUMMARY_CSV}")


if __name__ == '__main__':
    main()
