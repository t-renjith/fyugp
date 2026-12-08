#!/usr/bin/env python3
"""
Generate Department-Wise & Course-Wise CSVs and PDFs for Sem 2 MDC Allotment.
Outputs to sem 2/Published/:
  - Department Wise/*.csv
  - Course Wise/*.csv
  - Department_Wise_PDFs/*.pdf
  - Course_Wise_PDFs/*.pdf
"""

import csv
import os
import re
import unicodedata
from fpdf import FPDF

SEM2_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_CSV = os.path.join(SEM2_DIR, 'allotment_results.csv')
COURSES_CSV = os.path.join(SEM2_DIR, 'Courses.csv')
PUB_DIR = os.path.join(SEM2_DIR, 'Published')
DEPT_CSV_DIR = os.path.join(PUB_DIR, 'Department Wise')
COURSE_CSV_DIR = os.path.join(PUB_DIR, 'Course Wise')
DEPT_PDF_DIR = os.path.join(PUB_DIR, 'Department_Wise_PDFs')
COURSE_PDF_DIR = os.path.join(PUB_DIR, 'Course_Wise_PDFs')


def normalize_department(raw):
    s = raw.strip().upper()
    mapping = [
        ('ARABIC', 'Arabic'),
        ('BOTANY', 'Botany'),
        ('CHEMISTRY', 'Chemistry'),
        ('COMPUTER', 'Computer Science'),
        ('BSC CS', 'Computer Science'),
        ('COMMERCE', 'Commerce'),
        ('COM', 'Commerce'),
        ('ECONOMIC', 'Economics'),
        ('ENG', 'English'),
        ('GEOLOGY', 'Geology'),
        ('HISTORY', 'History'),
        ('KANNADA', 'Kannada'),
        ('MALAYAL', 'Malayalam'),
        ('MATHEMAT', 'Mathematics'),
        ('PHYSICS', 'Physics'),
        ('ZOOLOGY', 'Zoology'),
    ]
    for key, canonical in mapping:
        if key in s:
            return canonical
    return raw.strip().title()


def clean_pdf_text(text):
    norm = unicodedata.normalize('NFKD', str(text))
    return norm.encode('latin-1', 'ignore').decode('latin-1').strip()


def safe_filename(text):
    return re.sub(r'[\\/:*?"<>|]', '_', text).strip()


class AllotmentPDF(FPDF):
    def __init__(self, title_text, subtitle_text=''):
        super().__init__(orientation='P', unit='mm', format='A4')
        self.title_text = clean_pdf_text(title_text)
        self.subtitle_text = clean_pdf_text(subtitle_text)
        self.set_margins(12, 12, 12)
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_font('helvetica', 'B', 13)
        self.cell(0, 7, 'FYUGP SEMESTER 2 - MDC COURSE ALLOTMENT', align='C', new_x='LMARGIN', new_y='NEXT')
        self.set_font('helvetica', 'B', 11)
        self.set_text_color(40, 40, 40)
        self.cell(0, 6, self.title_text, align='C', new_x='LMARGIN', new_y='NEXT')
        if self.subtitle_text:
            self.set_font('helvetica', 'I', 9)
            self.set_text_color(80, 80, 80)
            self.cell(0, 5, self.subtitle_text, align='C', new_x='LMARGIN', new_y='NEXT')
        self.set_text_color(0, 0, 0)
        self.ln(3)

    def footer(self):
        self.set_y(-12)
        self.set_font('helvetica', 'I', 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, f'Page {self.page_no()}', align='C')


def render_table(pdf, headers, rows, col_widths, alignments):
    with pdf.table(col_widths=col_widths, text_align=alignments, line_height=6.2) as table:
        hdr_row = table.row()
        pdf.set_font('helvetica', 'B', 9)
        for h in headers:
            hdr_row.cell(h)
        pdf.set_font('helvetica', '', 8.5)
        for r in rows:
            row = table.row()
            for val in r:
                row.cell(clean_pdf_text(val))


def main():
    for d in (DEPT_CSV_DIR, COURSE_CSV_DIR, DEPT_PDF_DIR, COURSE_PDF_DIR):
        os.makedirs(d, exist_ok=True)

    with open(COURSES_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        courses = {
            r['Course Code'].strip(): (r['Dept'].strip(), r['Course Name'].strip())
            for r in csv.DictReader(f)
        }

    with open(RESULTS_CSV, mode='r', encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))

    # 1. Department-wise CSVs & PDFs
    by_dept = {}
    for r in rows:
        dept = normalize_department(r['Department'])
        by_dept.setdefault(dept, []).append(r)

    for dept, s_list in sorted(by_dept.items()):
        s_sorted = sorted(s_list, key=lambda x: x['Admission Number'].upper())
        csv_path = os.path.join(DEPT_CSV_DIR, f'{safe_filename(dept)}.csv')
        with open(csv_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['Sl. No.', 'Admission Number', 'Name', 'Department', 'MDC Allotted Code'])
            writer.writeheader()
            for idx, s in enumerate(s_sorted, start=1):
                writer.writerow({
                    'Sl. No.': idx,
                    'Admission Number': s['Admission Number'],
                    'Name': s['Name'],
                    'Department': dept,
                    'MDC Allotted Code': s['MDC Allotted Code'],
                })

        pdf = AllotmentPDF(f'Department of {dept}', f'Total Students: {len(s_sorted)}')
        pdf.add_page()
        data = [[idx, s['Admission Number'], s['Name'], s['MDC Allotted Code']] for idx, s in enumerate(s_sorted, start=1)]
        render_table(pdf, ['Sl. No.', 'Admission No.', 'Name', 'MDC Allotted Code'], data, [16, 36, 94, 40], ('C', 'C', 'L', 'C'))
        pdf.output(os.path.join(DEPT_PDF_DIR, f'{safe_filename(dept)}.pdf'))

    # 2. Course-wise CSVs & PDFs
    by_course = {code: [] for code in courses}
    for r in rows:
        code = r['MDC Allotted Code'].strip()
        if code in by_course:
            by_course[code].append((r, normalize_department(r['Department'])))

    for code, (c_dept, c_name) in sorted(courses.items()):
        s_list = by_course[code]
        stem = f'{safe_filename(code)} - {safe_filename(c_name)}'
        csv_path = os.path.join(COURSE_CSV_DIR, f'{stem}.csv')
        with open(csv_path, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['Sl. No.', 'Admission Number', 'Name', 'Department'])
            writer.writeheader()
            for idx, (s, dept) in enumerate(s_list, start=1):
                writer.writerow({
                    'Sl. No.': idx,
                    'Admission Number': s['Admission Number'],
                    'Name': s['Name'],
                    'Department': dept,
                })

        pdf = AllotmentPDF(f'{code} - {c_name}', f'Offering Dept: {c_dept} | Allotted Students: {len(s_list)}')
        pdf.add_page()
        data = [[idx, s['Admission Number'], s['Name'], dept] for idx, (s, dept) in enumerate(s_list, start=1)]
        if data:
            render_table(pdf, ['Sl. No.', 'Admission No.', 'Name', 'Department'], data, [16, 36, 86, 48], ('C', 'C', 'L', 'L'))
        else:
            pdf.set_font('helvetica', 'I', 10)
            pdf.cell(0, 10, 'No students allotted.', align='C')
        pdf.output(os.path.join(COURSE_PDF_DIR, f'{stem}.pdf'))

    print(f'Published {len(by_dept)} Department-wise CSVs & PDFs.')
    print(f'Published {len(courses)} Course-wise CSVs & PDFs.')


if __name__ == '__main__':
    main()
