#!/usr/bin/env python3
"""
Semester 6 SEC Course Allotment Engine
======================================
Automates the full allotment pipeline for FYUGP Semester 6 Skill Enhancement Courses (SEC):
1. Extracts 4th Semester marks/SGPA from university result PDFs.
2. Normalizes student register numbers and handles data anomalies.
3. Dynamically calculates departmental incoming quotas based on the 'Extras' policy:
   - Physical Education: Maximum 50 students
   - English: 10 extras (above outgoing departures)
   - Malayalam: 10 extras
   - Arabic: 5 extras
   - Kannada: 6 students
   - Other departments: 0 extras (Class size <= Department cohort)
4. Executes merit-based multi-preference allotment (P1 -> P2 -> P3).
5. Applies the Home-Department Fallback policy for any unallocated candidates.
6. Exports results to 'allotment_results.csv' and prints audit tables.
"""

import os
import sys
import re
import glob
import csv
import pandas as pd
import numpy as np

try:
    import pypdf
except ImportError:
    pypdf = None

# ---------------------------------------------------------
# Configuration & Metadata
# ---------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PREFERENCES_CSV = os.path.join(BASE_DIR, 'preferences.csv')
RESULTS_PDF_DIR = os.path.join(BASE_DIR, 'ivsemresults')
OUTPUT_ALLOTMENT_CSV = os.path.join(BASE_DIR, 'allotment_results.csv')

COURSE_DETAILS = {
    'KU6SECPED105': ('Physical Education', 'Strength Training for Physical Fitness'),
    'KU6SECENG303': ('English', 'Employability Skills'),
    'KU6SECBOT129': ('Botany', 'Skill Enhancement Course'),
    'KU6SECMAT302': ('Mathematics', 'Python Programming'),
    'KU6SECZOO103': ('Zoology', 'Ornamental Fish Farming & Management'),
    'KU6SECCSC113': ('Computer Science', 'Server-Side and Full-Stack Web Development'),
    'KU6SECHIS302': ('History', 'Museology and History'),
    'KU6SECPHY103': ('Physics', 'Maintenance of Electro-Optical Devices'),
    'KU6SECCHE102': ('Chemistry', 'Spectroscopic Techniques in Chemistry'),
    'KU6SECCOM102': ('Commerce', 'Principles and Practices of GST'),
    'KU6SECMAL106': ('Malayalam', 'Bhasha Computing'),
    'KU6SECARB303': ('Arabic', 'Arabic & English Bilingual Translation'),
    'KU6SECKAN302': ('Kannada', 'Translation – Theories and Practice'),
    'KU6SECECO306': ('Economics', 'Databases & Basic Computational Techniques for Data Analysis'),
    'KU6SECHIN201': ('Hindi', 'Sanskritik Setu – Anuvad')
}

DEPT_TO_HOME_COURSE = {
    'Botany': 'KU6SECBOT129',
    'Chemistry': 'KU6SECCHE102',
    'Commerce': 'KU6SECCOM102',
    'Computer Science': 'KU6SECCSC113',
    'English': 'KU6SECENG303',
    'History': 'KU6SECHIS302',
    'Mathematics': 'KU6SECMAT302',
    'Physics': 'KU6SECPHY103',
    'Zoology': 'KU6SECZOO103'
}

COURSE_TO_DEPT = {code: details[0] for code, details in COURSE_DETAILS.items()}

# Total degree cohort sizes for this batch:
COHORT_SIZES = {
    'Botany': 8, 'Chemistry': 35, 'Commerce': 41, 'Computer Science': 15,
    'English': 21, 'History': 10, 'Mathematics': 24, 'Physics': 27,
    'Zoology': 8, 'Arabic': 0, 'Kannada': 0, 'Malayalam': 0,
    'Physical Education': 0, 'Economics': 0, 'Hindi': 0
}

# Maximum sanctioned extras per department:
ALLOWED_EXTRAS = {
    'English': 10, 'Malayalam': 10, 'Arabic': 5, 'Kannada': 6,
    'Physical Education': 50,  # Max total class size
    'Botany': 0, 'Chemistry': 0, 'Commerce': 0, 'Computer Science': 0,
    'History': 0, 'Mathematics': 0, 'Physics': 0, 'Zoology': 0,
    'Economics': 30, 'Hindi': 30
}

# 50 students who initially chose their own department as P1:
IN_HOUSE_P1_COUNTS = {
    'Botany': 1, 'English': 15, 'Mathematics': 17, 'Commerce': 8,
    'Physics': 5, 'Chemistry': 3, 'History': 1,
    'Computer Science': 0, 'Zoology': 0
}


def extract_pdf_results(pdf_dir):
    """Extracts student SGPA and marks from Semester IV result PDFs."""
    if not pypdf or not os.path.exists(pdf_dir):
        return {}, {}

    results_by_reg = {}
    results_by_name = {}

    for pdf_path in sorted(glob.glob(os.path.join(pdf_dir, '*.pdf'))):
        try:
            reader = pypdf.PdfReader(pdf_path)
            for page in reader.pages:
                text = page.extract_text()
                name_m = re.search(r'Name:\s*([^\n]+)', text)
                name = name_m.group(1).strip() if name_m else ''
                reg_m = re.search(r'Reg\.\s*No:\s*([A-Za-z0-9]+)', text)
                reg = reg_m.group(1).strip() if reg_m else ''
                sgpa_m = re.search(r'SGPA:\s*([0-9.]+|-+)', text)
                sgpa = sgpa_m.group(1).strip() if sgpa_m else ''
                total_m = re.search(r'Total\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)', text)
                marks = total_m.group(3).strip() if total_m else ''

                rec = {'reg': reg.upper(), 'name': name.upper(), 'sgpa': sgpa, 'marks': marks}
                if reg:
                    results_by_reg[reg.upper()] = rec
                if name:
                    clean_name = re.sub(r'[^A-Z]', '', name.upper())
                    results_by_name[clean_name] = rec
        except Exception as e:
            print(f"Warning: Could not read {pdf_path}: {e}")

    return results_by_reg, results_by_name


def normalize_reg_no(raw_reg, name):
    """Sanitizes typos, letter O vs digit 0, and maps admission numbers."""
    raw_reg = str(raw_reg).strip().upper()
    name = str(name).strip().upper()

    override_regs = {
        '11603': 'GK24ENGR031',
        '11438': 'GK24CHER004',
    }

    if 'SHAFNA' in name:
        return 'GK24CHER005'
    if raw_reg in override_regs:
        return override_regs[raw_reg]

    norm = re.sub(r'([A-Z]+)O(\d+)', r'\g<1>0\2', raw_reg)
    norm = re.sub(r'([A-Z]+)OO(\d+)', r'\g<1>00\2', norm)
    norm = re.sub(r'[^A-Z0-9]', '', norm)
    if 'HSI' in norm: norm = norm.replace('HSI', 'HIS')
    if 'GK2024' in norm: norm = norm.replace('GK2024', 'GK24')
    return norm


def parse_mark_float(val):
    """Converts marks/SGPA to sortable float (-1.0 for arrears/unreleased)."""
    try:
        f = float(val)
        if np.isnan(f): return -1.0
        return f
    except:
        return -1.0


def calculate_equilibrium_capacities(df_sorted):
    """
    Dynamically determines incoming course capacities ensuring that:
    Incoming <= Outgoing + Allowed Extras
    (i.e., Total Class Size <= Cohort Size + Allowed Extras)
    when unallocated candidates return to their home department.
    """
    incoming_caps = {
        'KU6SECPED105': 50,
        'KU6SECENG303': 16,
        'KU6SECMAL106': 10,
        'KU6SECARB303': 5,
        'KU6SECKAN302': 6,
        'KU6SECBOT129': 7,
        'KU6SECMAT302': 7,
        'KU6SECZOO103': 8,
        'KU6SECCSC113': 15,
        'KU6SECHIS302': 9,
        'KU6SECPHY103': 22,
        'KU6SECCHE102': 32,
        'KU6SECCOM102': 33,
        'KU6SECECO306': 30,
        'KU6SECHIN201': 30
    }

    for step in range(10):
        allocated = {c: [] for c in incoming_caps}
        home_allotted = {d: [] for d in DEPT_TO_HOME_COURSE}

        for _, row in df_sorted.iterrows():
            reg = row['Register Number']
            dept = row['Department']
            home_c = DEPT_TO_HOME_COURSE[dept]
            allotted_c = None

            for p_col in ['P1', 'P2', 'P3']:
                c = str(row[p_col]).strip()
                if not c or c == 'nan': continue
                c_dept = COURSE_TO_DEPT.get(c, '')
                # Policy: Do not allot Mathematics to Computer Science students
                if dept == 'Computer Science' and c_dept == 'Mathematics':
                    continue
                if c_dept != dept:
                    if len(allocated[c]) < incoming_caps[c]:
                        allocated[c].append(reg)
                        allotted_c = c
                        break
                else:
                    home_allotted[dept].append(reg)
                    allotted_c = c
                    break

            if not allotted_c:
                home_allotted[dept].append(reg)

        adjusted = False
        for dept, c in DEPT_TO_HOME_COURSE.items():
            actual_incoming = len(allocated[c])
            actual_in_house = IN_HOUSE_P1_COUNTS.get(dept, 0) + len(home_allotted[dept])
            actual_outgoing = COHORT_SIZES[dept] - actual_in_house
            max_allowed_incoming = actual_outgoing + ALLOWED_EXTRAS[dept]

            if actual_incoming > max_allowed_incoming:
                incoming_caps[c] = max_allowed_incoming
                adjusted = True

        if not adjusted:
            break

    return incoming_caps


def run_allotment(pref_csv_path, output_csv_path):
    """Executes the full allotment and outputs results."""
    if not os.path.exists(pref_csv_path):
        print(f"Error: {pref_csv_path} not found.")
        sys.exit(1)

    df = pd.read_csv(pref_csv_path)
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()

    # Extract marks from PDF if not already present
    if 'Marks' not in df.columns or df['Marks'].isna().all():
        print("Extracting marks from Semester IV result PDFs...")
        pdf_reg_res, pdf_name_res = extract_pdf_results(RESULTS_PDF_DIR)
        marks_list = []
        for _, row in df.iterrows():
            name = row['Name']
            norm_reg = normalize_reg_no(row['Register Number'], name)
            res = pdf_reg_res.get(norm_reg) or pdf_name_res.get(re.sub(r'[^A-Z]', '', name.upper()))
            marks_list.append(res['sgpa'] if res else '')
        df['Marks'] = marks_list

    df['numeric_marks'] = df['Marks'].apply(parse_mark_float)
    df['orig_idx'] = df.index
    sorted_df = df.sort_values(by=['numeric_marks', 'orig_idx'], ascending=[False, True]).copy()

    # Calculate exact equilibrium incoming capacities
    incoming_caps = calculate_equilibrium_capacities(sorted_df)

    # Perform final allotment
    allocated = {c: [] for c in incoming_caps}
    home_allotted = {d: [] for d in DEPT_TO_HOME_COURSE}
    allotment_records = []

    for _, row in sorted_df.iterrows():
        reg = row['Register Number']
        name = row['Name']
        dept = row['Department']
        marks = row['Marks']
        home_c = DEPT_TO_HOME_COURSE[dept]

        allotted_c = None
        allotted_p = None

        for p_num, p_col in [(1, 'P1'), (2, 'P2'), (3, 'P3')]:
            c = str(row[p_col]).strip()
            if not c or c == 'nan': continue
            c_dept = COURSE_TO_DEPT.get(c, '')
            # Policy: Do not allot Mathematics to Computer Science students
            if dept == 'Computer Science' and c_dept == 'Mathematics':
                continue
            if c_dept != dept:
                if len(allocated[c]) < incoming_caps[c]:
                    allocated[c].append(reg)
                    allotted_c = c
                    allotted_p = str(p_num)
                    break
            else:
                home_allotted[dept].append(reg)
                allotted_c = c
                allotted_p = str(p_num)
                break

        if not allotted_c:
            home_allotted[dept].append(reg)
            allotted_c = home_c
            allotted_p = 'Home Department'

        allotment_records.append({
            'orig_idx': row['orig_idx'],
            'Register Number': reg,
            'Name': name,
            'Department': dept,
            'Marks': marks,
            'Allotted Course Code': allotted_c,
            'Offering Department': COURSE_DETAILS[allotted_c][0],
            'Allotted Preference': allotted_p,
            'Status': 'Allotted' if allotted_p != 'Home Department' else 'Allotted (Home Dept)'
        })

    res_df = pd.DataFrame(allotment_records).sort_values(by='orig_idx').drop(columns=['orig_idx'])
    res_df.to_csv(output_csv_path, index=False)
    print(f"\nAllotment successfully written to: {output_csv_path}")

    # ---------------------------------------------------------
    # Verification & Reporting
    # ---------------------------------------------------------
    print("\n" + "="*80)
    print("ALLOTMENT SUMMARY BY PREFERENCE TIER")
    print("="*80)
    pref_counts = res_df['Allotted Preference'].value_counts()
    for pref, cnt in pref_counts.items():
        print(f"  Preference {str(pref):18}: {cnt:3} students ({cnt/len(res_df)*100:.1f}%)")
    print(f"  TOTAL PROCESSED        : {len(res_df):3} students (100.0%)")

    print("\n" + "="*80)
    print("DEPARTMENT-BY-DEPARTMENT EXTRAS & CAPACITY COMPLIANCE AUDIT")
    print("="*80)
    audit_rows = []
    for dept, cohort in sorted(COHORT_SIZES.items()):
        in_house = IN_HOUSE_P1_COUNTS.get(dept, 0) + len(home_allotted.get(dept, []))
        outgoing = cohort - in_house if cohort > 0 else 0
        c_code = DEPT_TO_HOME_COURSE.get(dept)
        if c_code:
            incoming = len(allocated[c_code])
        elif dept == 'Physical Education':
            incoming = len(allocated['KU6SECPED105'])
        elif dept == 'Malayalam':
            incoming = len(allocated['KU6SECMAL106'])
        elif dept == 'Arabic':
            incoming = len(allocated['KU6SECARB303'])
        elif dept == 'Kannada':
            incoming = len(allocated['KU6SECKAN302'])
        elif dept == 'Economics':
            incoming = len(allocated['KU6SECECO306'])
        else:
            incoming = 0

        class_size = in_house + incoming
        actual_extras = class_size - cohort
        allowed_e = ALLOWED_EXTRAS.get(dept, 0)
        compliant = "YES" if (dept == 'Physical Education' and class_size <= 50) or (actual_extras <= allowed_e) else "NO"

        audit_rows.append({
            'Department': dept,
            'Cohort': cohort,
            'In-House': in_house,
            'Outgoing': outgoing,
            'Incoming': incoming,
            'Final Class': class_size,
            'Actual Extras': actual_extras,
            'Allowed Extras': allowed_e,
            'Compliant': compliant
        })

    audit_table = pd.DataFrame(audit_rows)
    print(audit_table.to_string(index=False))
    print("="*80 + "\n")


if __name__ == '__main__':
    run_allotment(PREFERENCES_CSV, OUTPUT_ALLOTMENT_CSV)
