#!/usr/bin/env python3
"""
Enrich sem 2/Preferences.csv with Plus Two 'Marks' and 'Category' from sem 1/,
and generate sem 2/capacity.csv with the 11-category reservation seat breakdown.
"""

import csv
import math
import os
import re
import unicodedata

SEM2_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SEM2_DIR)
SEM1_DIR = os.path.join(ROOT_DIR, 'sem 1')

PREFS_CSV = os.path.join(SEM2_DIR, 'Preferences.csv')
COURSES_CSV = os.path.join(SEM2_DIR, 'Courses.csv')
CAPACITY_CSV = os.path.join(SEM2_DIR, 'capacity.csv')

RESERVATION_PCT = {
    'General': 0.45,
    'PWD': 0.05,
    'SC': 0.15,
    'ST': 0.05,
    'EWS': 0.10,
    'SEBC EZ': 0.08,
    'SEBC MUSLIM': 0.07,
    'OBH': 0.02,
    'KLM': 0.01,
    'OBX': 0.01,
    'SEBC LC': 0.01,
}


def clean_alpha(text):
    ascii_text = unicodedata.normalize('NFKD', str(text)).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^A-Z]', '', ascii_text.upper())


def load_sem1_records():
    sem1_files = [
        os.path.join(SEM1_DIR, 'fourth allotment', 'allotment_results.csv'),
        os.path.join(SEM1_DIR, 'third allotment', 'allotment_results.csv'),
        os.path.join(SEM1_DIR, 'Second allotment.', 'allotment_results.csv'),
        os.path.join(SEM1_DIR, 'SEM 1 Allotment', 'allotment_results.csv'),
        os.path.join(SEM1_DIR, 'SEM 1 Allotment', 'preferences.csv'),
        os.path.join(SEM1_DIR, 'Second allotment.', 'Preferences 2.csv'),
        os.path.join(SEM1_DIR, 'third allotment', 'Preferences 3.csv'),
    ]

    by_adm = {}
    by_name = {}
    for path in sem1_files:
        if not os.path.exists(path):
            continue
        with open(path, mode='r', encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                r = {k.strip(): v.strip() for k, v in r.items() if k is not None}
                adm = r.get('Admission Number', '').strip().upper()
                name = r.get('Name') or r.get('Name (Full name in block letters)', '')
                marks = (
                    r.get('Marks')
                    or r.get('Higher Secondary Final Score(Total marks out of 1200)')
                    or r.get('Higher Secondary Final Score (Total marks out of 1200)', '')
                )
                cat = r.get('Category', '')
                if adm and marks and cat and adm not in by_adm:
                    by_adm[adm] = (marks, cat)
                cname = clean_alpha(name)
                if cname and marks and cat and cname not in by_name:
                    by_name[cname] = (marks, cat)
    return by_adm, by_name


def enrich_preferences(by_adm, by_name):
    with open(PREFS_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    for col in ('Category', 'Marks'):
        if col not in fieldnames:
            dept_idx = fieldnames.index('Department') + 1 if 'Department' in fieldnames else len(fieldnames)
            fieldnames.insert(dept_idx, col)

    name_aliases = {
        'AYSHATHIRFANA': 'AYSHATHIRFANAA',
    }

    matched = 0
    unmatched = []
    for r in rows:
        adm = r['Admission Number'].strip().upper()
        cname = name_aliases.get(clean_alpha(r['Name']), clean_alpha(r['Name']))
        rec = by_adm.get(adm) or by_name.get(cname)
        if rec:
            marks, cat = rec
            matched += 1
        else:
            marks, cat = '0', 'General'
            unmatched.append((adm, r['Name'].strip(), r['Department'].strip()))
        r['Marks'] = marks
        r['Category'] = cat

    with open(PREFS_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Updated {PREFS_CSV}: {matched}/{len(rows)} matched from Sem 1, {len(unmatched)} defaulted to Marks=0, Category=General.")


def generate_capacities():
    categories = list(RESERVATION_PCT.keys())
    fieldnames = ['Department', 'Code', 'Course', 'Type', 'Total Capacity'] + categories

    with open(COURSES_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        courses = list(csv.DictReader(f))

    out_rows = []
    for c in courses:
        total_cap = int(c['Capacity'].strip())
        row = {
            'Department': c['Dept'].strip(),
            'Code': c['Course Code'].strip(),
            'Course': c['Course Name'].strip(),
            'Type': 'MDC',
            'Total Capacity': total_cap,
        }
        allocated_seats = 0
        for cat in categories:
            if cat == 'General':
                continue
            seats = int(math.floor((total_cap * RESERVATION_PCT[cat]) + 0.5))
            row[cat] = seats
            allocated_seats += seats
        row['General'] = total_cap - allocated_seats
        out_rows.append(row)

    with open(CAPACITY_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(out_rows)

    print(f"Generated {CAPACITY_CSV} for {len(out_rows)} MDC courses.")


def main():
    by_adm, by_name = load_sem1_records()
    enrich_preferences(by_adm, by_name)
    generate_capacities()


if __name__ == '__main__':
    main()
