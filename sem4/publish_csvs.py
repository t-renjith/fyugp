#!/usr/bin/env python3
"""
Generate Department-Wise and Course-Wise CSV files for Sem 4 allotment.
Combines:
  - sem4/allotment_results.csv (SEC)
  - sem4/allotment_results_vac.csv (VAC1 & VAC2)
Outputs to:
  - sem4/Published/Department Wise/<Department>.csv
  - sem4/Published/Course Wise/<Course Code> - <Course Name>.csv
"""

import csv
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SEC_RESULTS_CSV = os.path.join(BASE_DIR, 'allotment_results.csv')
VAC_RESULTS_CSV = os.path.join(BASE_DIR, 'allotment_results_vac.csv')
COURSES_CSV = os.path.join(BASE_DIR, 'courses.csv')
PUB_DIR = os.path.join(BASE_DIR, 'Published')
DEPT_DIR = os.path.join(PUB_DIR, 'Department Wise')
COURSE_DIR = os.path.join(PUB_DIR, 'Course Wise')


REG_ALIASES = {
    '12902': 'GK25ARBR015',
}


def normalize_reg(raw):
    reg = re.sub(r'[^A-Z0-9]', '', str(raw).strip().upper())
    reg = re.sub(r'([A-Z]+)O+(\d+)', lambda m: m.group(1) + '0' * (len(m.group(0)) - len(m.group(1)) - len(m.group(2))) + m.group(2), reg)
    reg = re.sub(r'^(GK25[A-Z]{3}R)0(\d{3})$', r'\1\2', reg)
    return REG_ALIASES.get(reg, reg)


def normalize_department(raw):
    s = raw.strip().upper()
    mapping = [
        ('ARABIC', 'Arabic'),
        ('BOTANY', 'Botany'),
        ('CHEMISTRY', 'Chemistry'),
        ('COMPUTER', 'Computer Science'),
        ('COMMERCE', 'Commerce'),
        ('COM', 'Commerce'),
        ('ECONOMIC', 'Economics'),
        ('ENGLISH', 'English'),
        ('GEOLOGY', 'Geology'),
        ('HISTORY', 'History'),
        ('KANNADA', 'Kannada'),
        ('MALAYAL', 'Malayalam'),
        ('MATHEMATIC', 'Mathematics'),
        ('PHYSICS', 'Physics'),
        ('ZOOLOGY', 'Zoology'),
    ]
    for key, canonical in mapping:
        if key in s:
            return canonical
    return raw.strip().title()


def safe_filename(text):
    return re.sub(r'[\\/:*?"<>|]', '_', text).strip()


def main():
    os.makedirs(DEPT_DIR, exist_ok=True)
    os.makedirs(COURSE_DIR, exist_ok=True)

    with open(COURSES_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        courses = {
            r['Course Code'].strip(): {
                'dept': r['Dept'].strip(),
                'code': r['Course Code'].strip(),
                'name': r['Course Name'].strip(),
                'type': re.sub(r'\s+', '', r['Course Type'].strip().upper()),
            }
            for r in csv.DictReader(f)
        }

    # Merge SEC and VAC results by normalized Register Number
    students = {}

    if os.path.exists(SEC_RESULTS_CSV):
        with open(SEC_RESULTS_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                reg_key = normalize_reg(r['Register Number'])
                students[reg_key] = {
                    'Register Number': r['Register Number'].strip(),
                    'Name': r['Name'].strip(),
                    'Department': normalize_department(r['Department']),
                    'VAC1 Allotted Code': 'Not Allotted',
                    'VAC2 Allotted Code': 'Not Allotted',
                    'SEC Allotted Code': r['SEC Allotted Code'].strip() or 'Not Allotted',
                }

    if os.path.exists(VAC_RESULTS_CSV):
        with open(VAC_RESULTS_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                reg_key = normalize_reg(r['Register Number'])
                if reg_key in students:
                    students[reg_key]['VAC1 Allotted Code'] = r['VAC1 Allotted Code'].strip() or 'Not Allotted'
                    students[reg_key]['VAC2 Allotted Code'] = r['VAC2 Allotted Code'].strip() or 'Not Allotted'
                else:
                    students[reg_key] = {
                        'Register Number': r['Register Number'].strip(),
                        'Name': r['Name'].strip(),
                        'Department': normalize_department(r['Department']),
                        'VAC1 Allotted Code': r['VAC1 Allotted Code'].strip() or 'Not Allotted',
                        'VAC2 Allotted Code': r['VAC2 Allotted Code'].strip() or 'Not Allotted',
                        'SEC Allotted Code': 'Not Allotted',
                    }

    merged_rows = list(students.values())

    # 1. Department-wise CSVs
    by_dept = {}
    for r in merged_rows:
        by_dept.setdefault(r['Department'], []).append(r)

    dept_fields = [
        'Sl. No.', 'Register Number', 'Name', 'Department',
        'VAC1 Allotted Code', 'VAC2 Allotted Code', 'SEC Allotted Code',
    ]

    for dept, s_list in sorted(by_dept.items()):
        s_list_sorted = sorted(s_list, key=lambda x: x['Register Number'].upper())
        out_path = os.path.join(DEPT_DIR, f"{safe_filename(dept)}.csv")
        with open(out_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=dept_fields)
            writer.writeheader()
            for idx, s in enumerate(s_list_sorted, start=1):
                writer.writerow({
                    'Sl. No.': idx,
                    'Register Number': s['Register Number'],
                    'Name': s['Name'],
                    'Department': dept,
                    'VAC1 Allotted Code': s['VAC1 Allotted Code'],
                    'VAC2 Allotted Code': s['VAC2 Allotted Code'],
                    'SEC Allotted Code': s['SEC Allotted Code'],
                })

    # 2. Course-wise CSVs (VAC1, VAC2, SEC)
    by_course = {code: [] for code in courses}
    for r in merged_rows:
        for slot_col in ('VAC1 Allotted Code', 'VAC2 Allotted Code', 'SEC Allotted Code'):
            code = r[slot_col].strip()
            if code in by_course:
                by_course[code].append(r)

    course_fields = ['Sl. No.', 'Register Number', 'Name', 'Department']
    for code, c_info in sorted(courses.items()):
        s_list = sorted(by_course[code], key=lambda x: x['Register Number'].upper())
        out_path = os.path.join(COURSE_DIR, f"{safe_filename(code)} - {safe_filename(c_info['name'])}.csv")
        with open(out_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=course_fields)
            writer.writeheader()
            for idx, s in enumerate(s_list, start=1):
                writer.writerow({
                    'Sl. No.': idx,
                    'Register Number': s['Register Number'],
                    'Name': s['Name'],
                    'Department': s['Department'],
                })

    print(f"Merged {len(merged_rows)} unique students (SEC + VAC).")
    print(f"Generated {len(by_dept)} Department-wise CSVs in: {DEPT_DIR}")
    print(f"Generated {len(courses)} Course-wise CSVs in: {COURSE_DIR}")


if __name__ == '__main__':
    main()
