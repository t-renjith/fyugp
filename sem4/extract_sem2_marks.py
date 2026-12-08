#!/usr/bin/env python3
"""
Extract Sem 2 SGPA from PDFs, correct Register Numbers (admission numbers / typos),
and update 'Sem 2 SGPA' in sem4/preferences.csv.
"""

import csv
import glob
import os
import re
import unicodedata
import pypdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_PDF_DIR = os.path.join(BASE_DIR, 'sem 2 results')
PREFERENCES_CSV = os.path.join(BASE_DIR, 'preferences.csv')


def clean_alpha(text):
    """Normalizes Unicode fancy fonts and strips non-A-Z characters."""
    ascii_text = unicodedata.normalize('NFKD', str(text)).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^A-Z]', '', ascii_text.upper())


def normalize_reg(raw_reg):
    """Normalizes register number typos (O vs 0, spaces, GK26->GK25, GCK25->GK25, etc.)."""
    reg = re.sub(r'[^A-Z0-9]', '', str(raw_reg).strip().upper())
    reg = re.sub(r'^GCK25', 'GK25', reg)
    reg = re.sub(r'^GK26', 'GK25', reg)
    reg = re.sub(r'^GK([A-Z]{3,}R\d+)$', r'GK25\1', reg)
    reg = reg.replace('GK25KNR', 'GK25KANR')
    reg = re.sub(r'^(GK25[A-Z]{3})(\d{3})$', r'\1R\2', reg)
    reg = re.sub(r'([A-Z]+)O+(\d+)', lambda m: m.group(1) + '0' * (len(m.group(0)) - len(m.group(1)) - len(m.group(2))) + m.group(2), reg)
    # Fix extra zero like GK25KANR0014 -> GK25KANR014
    reg = re.sub(r'^(GK25[A-Z]{3}R)0(\d{3})$', r'\1\2', reg)
    return reg


def extract_pdf_records(pdf_dir):
    """Extracts {reg: sgpa} and {clean_name: (reg, sgpa)} from all Sem 2 result PDFs."""
    by_reg = {}
    by_name = {}

    for pdf_path in sorted(glob.glob(os.path.join(pdf_dir, '*.pdf'))):
        reader = pypdf.PdfReader(pdf_path)
        for page in reader.pages:
            text = page.extract_text()
            name_m = re.search(r'Name:\s*([^\n]+)', text)
            reg_m = re.search(r'Reg\.\s*No:\s*([A-Za-z0-9]+)', text)
            sgpa_m = re.search(r'SGPA:\s*([0-9.]+|-+)', text)

            if not sgpa_m or not reg_m:
                continue
            reg = reg_m.group(1).strip().upper()
            sgpa = sgpa_m.group(1).strip()
            by_reg[reg] = sgpa
            if name_m:
                by_name[clean_alpha(name_m.group(1))] = (reg, sgpa)

    return by_reg, by_name


def main():
    by_reg, by_name = extract_pdf_records(RESULTS_PDF_DIR)
    print(f"Extracted Sem 2 SGPA for {len(by_reg)} students from PDFs.")

    with open(PREFERENCES_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    if 'Sem 2 SGPA' not in fieldnames:
        if 'Sem 2 Marks' in fieldnames:
            fieldnames[fieldnames.index('Sem 2 Marks')] = 'Sem 2 SGPA'
        else:
            dept_idx = fieldnames.index('Department') + 1 if 'Department' in fieldnames else len(fieldnames)
            fieldnames.insert(dept_idx, 'Sem 2 SGPA')

    name_aliases = {
        'HALEEMATHFARAHANA': 'HALEEMATHFARHANA',
    }

    matched = 0
    reg_fixed = 0
    unmatched = []

    for row in rows:
        row.pop('Sem 2 Marks', None)
        orig_reg = row.get('Register Number', '').strip()
        reg_norm = normalize_reg(orig_reg)
        name_norm = name_aliases.get(clean_alpha(row.get('Name', '')), clean_alpha(row.get('Name', '')))

        if reg_norm in by_reg:
            sgpa = by_reg[reg_norm]
            if orig_reg != reg_norm:
                row['Register Number'] = reg_norm
                reg_fixed += 1
        elif name_norm in by_name:
            pdf_reg, sgpa = by_name[name_norm]
            # Replace admission numbers / PRNs / malformed reg numbers with official PDF Reg. No
            if orig_reg != pdf_reg:
                row['Register Number'] = pdf_reg
                reg_fixed += 1
        else:
            sgpa = ''
            unmatched.append((row.get('Name', '').strip(), orig_reg, row.get('Department', '').strip()))

        row['Sem 2 SGPA'] = '0' if (not sgpa or '-' in sgpa) else sgpa
        if sgpa:
            matched += 1

    with open(PREFERENCES_CSV, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Updated {PREFERENCES_CSV}: {matched}/{len(rows)} matched, {reg_fixed} Register Numbers corrected, {len(unmatched)} without Sem 2 PDF.")
    if unmatched:
        print("Unmatched students (no Sem 2 PDF record found):")
        for name, reg, dept in unmatched:
            print(f"  - {reg} | {name} | {dept}")


if __name__ == '__main__':
    main()
