#!/usr/bin/env python3
"""
Semester 4 VAC1 & VAC2 Course Allotment Engine
==============================================
1. Extracts Sem 1 & Sem 2 SGPA from Results/GK25/sem 1 & sem 2 PDFs.
2. When SGPA is withheld ('--') in a PDF, calculates SGPA directly from the
   course Credit Points: sum(C.P.) / Total Credits.
3. Updates sem4/preferences vac.csv with:
   - Sem 1 SGPA
   - Sem 2 SGPA
   - Average SGPA
4. Runs pure-merit allotment for VAC1 and VAC2 sorted by Average SGPA descending
   (tie-break by original row order), respecting capacities in sem4/courses.csv.
5. Writes:
   - sem4/allotment_results_vac.csv
   - sem4/allotment_summary_vac.csv
"""

import csv
import glob
import os
import re
import unicodedata
import pypdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
SEM1_PDF_DIR = os.path.join(ROOT_DIR, 'Results', 'GK25', 'sem 1')
SEM2_PDF_DIR = os.path.join(ROOT_DIR, 'Results', 'GK25', 'sem 2')
COURSES_CSV = os.path.join(BASE_DIR, 'courses.csv')
PREFS_VAC_CSV = os.path.join(BASE_DIR, 'preferences vac.csv')
RESULTS_VAC_CSV = os.path.join(BASE_DIR, 'allotment_results_vac.csv')
SUMMARY_VAC_CSV = os.path.join(BASE_DIR, 'allotment_summary_vac.csv')

COURSE_TAIL = re.compile(
    r'(?:-|\d+)\s+\d+\s+(?:O|A\+|A|B\+|B|C|P|F|Ab|AB)\s+(\d+)\s+(?:P|F|Ab|AB)\s*$',
    re.M,
)

NAME_ALIASES = {
    'HALEEMATHFARAHANA': 'HALEEMATHFARHANA',
    'FATHIMATHAMNAJASMINKM': 'FATHIMATHAMNAJASMINEKM',
}


def clean_alpha(text):
    ascii_text = unicodedata.normalize('NFKD', str(text)).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^A-Z]', '', ascii_text.upper())


def normalize_reg(raw_reg):
    reg = re.sub(r'[^A-Z0-9]', '', str(raw_reg).strip().upper())
    reg = re.sub(r'^GCK25', 'GK25', reg)
    reg = re.sub(r'^GK26', 'GK25', reg)
    reg = re.sub(r'^GK([A-Z]{3,}R\d+)$', r'GK25\1', reg)
    reg = reg.replace('GK25KNR', 'GK25KANR')
    reg = re.sub(r'^(GK25[A-Z]{3})(\d{3})$', r'\1R\2', reg)
    reg = re.sub(
        r'([A-Z]+)O+(\d+)',
        lambda m: m.group(1) + '0' * (len(m.group(0)) - len(m.group(1)) - len(m.group(2))) + m.group(2),
        reg,
    )
    reg = re.sub(r'^(GK25[A-Z]{3}R)0(\d{3})$', r'\1\2', reg)
    return reg


def parse_pdf_dir(pdf_dir):
    """Returns (by_reg, by_name, stats) where values are (sgpa_float, was_calculated_bool)."""
    by_reg = {}
    by_name = {}
    calc_checked = 0
    calc_mismatch = 0
    calc_used = 0

    for pdf_path in sorted(glob.glob(os.path.join(pdf_dir, '*.pdf'))):
        reader = pypdf.PdfReader(pdf_path)
        for page in reader.pages:
            t = page.extract_text() or ''
            reg_m = re.search(r'Reg\.\s*No:\s*([A-Za-z0-9]+)', t)
            name_m = re.search(r'Name:\s*([^\n]+)', t)
            sgpa_m = re.search(r'SGPA:\s*([0-9.]+|-+)', t)
            tot_m = re.search(r'Total\s+(\d+)\s+\d+', t)
            if not reg_m:
                continue

            reg = reg_m.group(1).strip().upper()
            name = name_m.group(1).strip() if name_m else ''
            total_cr = int(tot_m.group(1)) if tot_m else 0
            cps = [int(x) for x in COURSE_TAIL.findall(t)]
            calc_sgpa = round(sum(cps) / total_cr, 2) if (total_cr > 0 and cps) else None

            raw_sgpa = sgpa_m.group(1).strip() if sgpa_m else '--'
            was_calc = False
            if raw_sgpa and '-' not in raw_sgpa:
                sgpa = float(raw_sgpa)
                if calc_sgpa is not None:
                    calc_checked += 1
                    if abs(calc_sgpa - sgpa) > 0.02:
                        calc_mismatch += 1
            else:
                sgpa = calc_sgpa if calc_sgpa is not None else 0.0
                was_calc = True
                calc_used += 1

            by_reg[reg] = (sgpa, was_calc)
            if name:
                by_name[clean_alpha(name)] = (reg, sgpa, was_calc)

    return by_reg, by_name, (calc_checked, calc_mismatch, calc_used)


def lookup_sgpa(orig_reg, raw_name, by_reg, by_name):
    reg_norm = normalize_reg(orig_reg)
    if reg_norm in by_reg:
        sgpa, was_calc = by_reg[reg_norm]
        return reg_norm, sgpa, was_calc, True

    name_norm = clean_alpha(raw_name)
    name_norm = NAME_ALIASES.get(name_norm, name_norm)
    if name_norm in by_name:
        pdf_reg, sgpa, was_calc = by_name[name_norm]
        return pdf_reg, sgpa, was_calc, True

    return orig_reg, 0.0, False, False


def load_vac_courses():
    courses = {}
    with open(COURSES_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            ctype = re.sub(r'\s+', '', r['Course Type'].strip().upper())
            if ctype in ('VAC1', 'VAC2'):
                code = r['Course Code'].strip()
                courses[code] = {
                    'dept': r['Dept'].strip(),
                    'code': code,
                    'name': r['Course Name'].strip(),
                    'type': ctype,
                    'capacity': int(r['Capacity'].strip()),
                    'allocated': 0,
                }
    return courses


def allot_slot(students, courses, pref_key, slot_type):
    for s in students:
        allotted_code = 'Not Allotted'
        allotted_dept = ''
        allotted_pref = 'N/A'
        for idx, code in enumerate(s[pref_key], start=1):
            if code and code in courses and courses[code]['type'] == slot_type:
                if courses[code]['allocated'] < courses[code]['capacity']:
                    courses[code]['allocated'] += 1
                    allotted_code = code
                    allotted_dept = courses[code]['dept']
                    allotted_pref = f'Pref {idx}'
                    break
        s[f'{slot_type}_code'] = allotted_code
        s[f'{slot_type}_dept'] = allotted_dept
        s[f'{slot_type}_pref'] = allotted_pref


def main():
    print("Parsing Sem 1 PDFs...")
    s1_reg, s1_name, s1_stats = parse_pdf_dir(SEM1_PDF_DIR)
    print(f"  Sem 1: {len(s1_reg)} students | calc verified: {s1_stats[0]} (mismatches: {s1_stats[1]}) | calc used for '--': {s1_stats[2]}")

    print("Parsing Sem 2 PDFs...")
    s2_reg, s2_name, s2_stats = parse_pdf_dir(SEM2_PDF_DIR)
    print(f"  Sem 2: {len(s2_reg)} students | calc verified: {s2_stats[0]} (mismatches: {s2_stats[1]}) | calc used for '--': {s2_stats[2]}")

    with open(PREFS_VAC_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        orig_fields = list(reader.fieldnames)
        rows = list(reader)

    v1_cols = [c for c in orig_fields if 'VAC1' in c.upper() or 'VAC 1' in c.upper()]
    v2_cols = [c for c in orig_fields if 'VAC2' in c.upper() or 'VAC 2' in c.upper()]

    # Insert Sem 1 SGPA, Sem 2 SGPA, Average SGPA right after Department
    new_fields = [c for c in orig_fields if c not in ('Sem 1 SGPA', 'Sem 2 SGPA', 'Average SGPA')]
    insert_at = new_fields.index('Department') + 1 if 'Department' in new_fields else len(new_fields)
    for col in ('Average SGPA', 'Sem 2 SGPA', 'Sem 1 SGPA'):
        new_fields.insert(insert_at, col)

    s1_missing = []
    s2_missing = []
    s1_calc_cnt = 0
    s2_calc_cnt = 0
    reg_fixed = 0

    students = []
    for idx, r in enumerate(rows):
        orig_reg = r['Register Number'].strip()
        name = r['Name'].strip()
        dept = r['Department'].strip()

        r1, sgpa1, c1, found1 = lookup_sgpa(orig_reg, name, s1_reg, s1_name)
        r2, sgpa2, c2, found2 = lookup_sgpa(orig_reg, name, s2_reg, s2_name)

        if found1 and r1 != orig_reg:
            r['Register Number'] = r1
            reg_fixed += 1
        elif found2 and r2 != orig_reg:
            r['Register Number'] = r2
            reg_fixed += 1

        if not found1:
            s1_missing.append((orig_reg, name, dept))
        elif c1:
            s1_calc_cnt += 1

        if not found2:
            s2_missing.append((orig_reg, name, dept))
        elif c2:
            s2_calc_cnt += 1

        avg = round((sgpa1 + sgpa2) / 2.0, 2)
        r['Sem 1 SGPA'] = f"{sgpa1:.2f}"
        r['Sem 2 SGPA'] = f"{sgpa2:.2f}"
        r['Average SGPA'] = f"{avg:.2f}"

        students.append({
            'orig_idx': idx,
            'reg': r['Register Number'].strip(),
            'name': name,
            'dept': dept,
            'sgpa1': sgpa1,
            'sgpa2': sgpa2,
            'avg': avg,
            'vac1_prefs': [r[c].strip() for c in v1_cols],
            'vac2_prefs': [r[c].strip() for c in v2_cols],
        })

    # Write updated preferences vac.csv
    with open(PREFS_VAC_CSV, mode='w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=new_fields)
        w.writeheader()
        w.writerows(rows)

    print(f"\nUpdated {PREFS_VAC_CSV}:")
    print(f"  Register Numbers normalized from PDFs: {reg_fixed}")
    print(f"  Sem 1 SGPA calculated from C.P.: {s1_calc_cnt} | Missing Sem 1 PDF: {len(s1_missing)}")
    if s1_missing:
        for m in s1_missing:
            print("    No Sem 1:", m)
    print(f"  Sem 2 SGPA calculated from C.P.: {s2_calc_cnt} | Missing Sem 2 PDF: {len(s2_missing)}")
    if s2_missing:
        for m in s2_missing:
            print("    No Sem 2:", m)

    # Sort strictly by Average SGPA descending (tie-break: original order)
    students.sort(key=lambda s: (-s['avg'], s['orig_idx']))

    courses = load_vac_courses()
    allot_slot(students, courses, 'vac1_prefs', 'VAC1')
    allot_slot(students, courses, 'vac2_prefs', 'VAC2')

    # Write allotment_results_vac.csv
    res_fields = [
        'Register Number', 'Name', 'Department',
        'Sem 1 SGPA', 'Sem 2 SGPA', 'Average SGPA',
        'VAC1 Allotted Code', 'VAC1 Offering Dept', 'VAC1 Pref',
        'VAC2 Allotted Code', 'VAC2 Offering Dept', 'VAC2 Pref',
    ]
    with open(RESULTS_VAC_CSV, mode='w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=res_fields)
        w.writeheader()
        for s in students:
            w.writerow({
                'Register Number': s['reg'],
                'Name': s['name'],
                'Department': s['dept'],
                'Sem 1 SGPA': f"{s['sgpa1']:.2f}",
                'Sem 2 SGPA': f"{s['sgpa2']:.2f}",
                'Average SGPA': f"{s['avg']:.2f}",
                'VAC1 Allotted Code': s['VAC1_code'],
                'VAC1 Offering Dept': s['VAC1_dept'],
                'VAC1 Pref': s['VAC1_pref'],
                'VAC2 Allotted Code': s['VAC2_code'],
                'VAC2 Offering Dept': s['VAC2_dept'],
                'VAC2 Pref': s['VAC2_pref'],
            })

    # Write allotment_summary_vac.csv
    sum_fields = ['Dept', 'Course Code', 'Course Name', 'Course Type', 'Capacity', 'Allocated', 'Remaining']
    with open(SUMMARY_VAC_CSV, mode='w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=sum_fields)
        w.writeheader()
        for c in sorted(courses.values(), key=lambda x: (x['type'], x['dept'], x['code'])):
            w.writerow({
                'Dept': c['dept'],
                'Course Code': c['code'],
                'Course Name': c['name'],
                'Course Type': c['type'],
                'Capacity': c['capacity'],
                'Allocated': c['allocated'],
                'Remaining': c['capacity'] - c['allocated'],
            })

    un_v1 = sum(1 for s in students if s['VAC1_code'] == 'Not Allotted')
    un_v2 = sum(1 for s in students if s['VAC2_code'] == 'Not Allotted')
    print(f"\nAllotment complete ({len(students)} students):")
    print(f"  VAC1 Not Allotted: {un_v1}")
    print(f"  VAC2 Not Allotted: {un_v2}")
    print(f"Wrote: {RESULTS_VAC_CSV}")
    print(f"Wrote: {SUMMARY_VAC_CSV}")


if __name__ == '__main__':
    main()
