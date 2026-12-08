#!/usr/bin/env python3
"""
Semester 4 Department-Wise & Course-Wise PDF Generator
======================================================
Generates PDF rosters from sem4/Published/Department Wise/*.csv
and sem4/Published/Course Wise/*.csv into:
  - sem4/Published/Department_Wise_PDFs/
  - sem4/Published/Course_Wise_PDFs/
"""

import csv
import glob
import os
import re
import unicodedata
from fpdf import FPDF

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COURSES_CSV = os.path.join(BASE_DIR, 'courses.csv')
PUB_DIR = os.path.join(BASE_DIR, 'Published')
DEPT_CSV_DIR = os.path.join(PUB_DIR, 'Department Wise')
DEPT_PDF_DIR = os.path.join(PUB_DIR, 'Department_Wise_PDFs')
COURSE_CSV_DIR = os.path.join(PUB_DIR, 'Course Wise')
COURSE_PDF_DIR = os.path.join(PUB_DIR, 'Course_Wise_PDFs')


def clean_pdf_text(text):
    """Normalizes fancy Unicode fonts to ASCII/Latin-1 safe text for Helvetica."""
    norm = unicodedata.normalize('NFKD', str(text))
    return norm.encode('latin-1', 'ignore').decode('latin-1').strip()


class AllotmentPDF(FPDF):
    def __init__(self, title_text, subtitle_text=''):
        super().__init__(orientation='P', unit='mm', format='A4')
        self.title_text = clean_pdf_text(title_text)
        self.subtitle_text = clean_pdf_text(subtitle_text)
        self.set_margins(12, 12, 12)
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_font('helvetica', 'B', 13)
        self.cell(0, 7, 'FYUGP SEMESTER 4 - VAC1, VAC2 & SEC ALLOTMENT', align='C', new_x='LMARGIN', new_y='NEXT')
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
        pdf.set_font('helvetica', 'B', 8.5)
        for h in headers:
            hdr_row.cell(h)

        pdf.set_font('helvetica', '', 8)
        for r in rows:
            row = table.row()
            for val in r:
                row.cell(clean_pdf_text(val))


def generate_dept_pdfs():
    os.makedirs(DEPT_PDF_DIR, exist_ok=True)
    headers = ['Sl.', 'Register No.', 'Name', 'VAC1 Code', 'VAC2 Code', 'SEC Code']
    col_widths = [12, 32, 64, 26, 26, 26]  # sum = 186 mm
    alignments = ('C', 'C', 'L', 'C', 'C', 'C')

    count = 0
    for csv_path in sorted(glob.glob(os.path.join(DEPT_CSV_DIR, '*.csv'))):
        dept = os.path.splitext(os.path.basename(csv_path))[0]
        with open(csv_path, mode='r', encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))

        pdf = AllotmentPDF(
            f'Department of {dept}',
            f'Total Students: {len(rows)}'
        )
        pdf.add_page()
        data = [
            [
                r['Sl. No.'],
                r['Register Number'],
                r['Name'],
                r['VAC1 Allotted Code'],
                r['VAC2 Allotted Code'],
                r['SEC Allotted Code'],
            ]
            for r in rows
        ]
        if data:
            render_table(pdf, headers, data, col_widths, alignments)
        pdf.output(os.path.join(DEPT_PDF_DIR, f'{dept}.pdf'))
        count += 1
    return count


def generate_course_pdfs():
    os.makedirs(COURSE_PDF_DIR, exist_ok=True)
    with open(COURSES_CSV, mode='r', encoding='utf-8-sig', newline='') as f:
        course_meta = {
            r['Course Code'].strip(): (
                r['Dept'].strip(),
                r['Course Name'].strip(),
                re.sub(r'\s+', '', r['Course Type'].strip().upper()),
            )
            for r in csv.DictReader(f)
        }

    headers = ['Sl. No.', 'Register Number', 'Name', 'Department']
    col_widths = [16, 36, 82, 52]  # sum = 186 mm
    alignments = ('C', 'C', 'L', 'L')

    count = 0
    for csv_path in sorted(glob.glob(os.path.join(COURSE_CSV_DIR, '*.csv'))):
        stem = os.path.splitext(os.path.basename(csv_path))[0]
        code = stem.split(' - ')[0].strip()
        dept, cname, ctype = course_meta.get(code, ('', stem, ''))

        with open(csv_path, mode='r', encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))

        pdf = AllotmentPDF(
            f'{code} - {cname}',
            f'Offering Dept: {dept} | Type: {ctype} | Allotted Students: {len(rows)}'
        )
        pdf.add_page()
        data = [
            [
                r['Sl. No.'],
                r['Register Number'],
                r['Name'],
                r['Department'],
            ]
            for r in rows
        ]
        if data:
            render_table(pdf, headers, data, col_widths, alignments)
        else:
            pdf.set_font('helvetica', 'I', 10)
            pdf.cell(0, 10, 'No students allotted to this course.', align='C')
        pdf.output(os.path.join(COURSE_PDF_DIR, f'{stem}.pdf'))
        count += 1
    return count


def main():
    d_count = generate_dept_pdfs()
    c_count = generate_course_pdfs()
    print(f'Generated {d_count} Department-wise PDFs in: {DEPT_PDF_DIR}')
    print(f'Generated {c_count} Course-wise PDFs in: {COURSE_PDF_DIR}')


if __name__ == '__main__':
    main()
