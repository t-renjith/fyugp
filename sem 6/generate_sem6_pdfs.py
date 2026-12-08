#!/usr/bin/env python3
"""
Semester 6 SEC Course-Wise & Department-Wise PDF Generator
==========================================================
Generates published CSV and PDF rosters for:
1. Course-wise allotments (students allotted to each course from other departments)
2. Department-wise allotments (students of each department allotted outside)

Constraint:
Excludes students who are allotted their own home department (Department == Offering Department).
"""

import os
import sys
import pandas as pd
from fpdf import FPDF

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALLOTMENT_CSV = os.path.join(BASE_DIR, 'allotment_results.csv')
PUB_DIR = os.path.join(BASE_DIR, 'Published')
COURSE_WISE_DIR = os.path.join(PUB_DIR, 'Course Wise')
COURSE_WISE_PDF_DIR = os.path.join(PUB_DIR, 'Course_Wise_PDFs')
DEPT_WISE_DIR = os.path.join(PUB_DIR, 'Department Wise')
DEPT_WISE_PDF_DIR = os.path.join(PUB_DIR, 'Department_Wise_PDFs')


class CustomPDF(FPDF):
    def __init__(self, title_text, subtitle_text=""):
        super().__init__(orientation='P', unit='mm', format='A4')
        self.title_text = title_text
        self.subtitle_text = subtitle_text
        self.set_margins(12, 12, 12)
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_font('helvetica', 'B', 13)
        self.cell(0, 7, 'FYUGP SEMESTER 6 - SEC COURSE ALLOTMENT', align='C', new_x='LMARGIN', new_y='NEXT')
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


def generate_pdf_table(pdf, headers, data_rows, col_widths, alignments):
    """Renders a styled table with headers and data rows."""
    with pdf.table(col_widths=col_widths, text_align=alignments, line_height=6.5) as table:
        # Header row
        header_row = table.row()
        pdf.set_font('helvetica', 'B', 9)
        for h in headers:
            header_row.cell(h)
        
        # Data rows
        pdf.set_font('helvetica', '', 8.5)
        for row_data in data_rows:
            row = table.row()
            for cell_value in row_data:
                row.cell(str(cell_value))


def generate_course_wise(df):
    os.makedirs(COURSE_WISE_DIR, exist_ok=True)
    os.makedirs(COURSE_WISE_PDF_DIR, exist_ok=True)

    courses = df['Allotted Course Code'].unique()
    headers = ['Sl. No.', 'Register Number', 'Name', 'Department']
    col_widths = [16, 35, 80, 55] # sum = 186 mm
    alignments = ('C', 'C', 'L', 'L')

    print(f"Generating Course-Wise PDFs for {len(courses)} courses...")
    for course_code in sorted(courses):
        c_df = df[df['Allotted Course Code'] == course_code].copy()
        offering_dept = c_df['Offering Department'].iloc[0]
        count = len(c_df)

        # Sort by merit (Marks descending, then name)
        c_df['num_marks'] = pd.to_numeric(c_df['Marks'], errors='coerce').fillna(-1)
        c_df = c_df.sort_values(by=['num_marks', 'Name'], ascending=[False, True])

        # Save CSV (without Marks or Preference)
        export_df = c_df[['Register Number', 'Name', 'Department']].copy()
        export_df.insert(0, 'Sl. No.', range(1, count + 1))
        csv_path = os.path.join(COURSE_WISE_DIR, f"{course_code}.csv")
        export_df.to_csv(csv_path, index=False)

        # Save PDF (without Marks or Preference)
        title = f"Course: {course_code} ({offering_dept})"
        subtitle = f"Total Allotted Students (from other departments): {count}"
        pdf = CustomPDF(title, subtitle)
        pdf.add_page()

        data_rows = []
        for idx, (_, row) in enumerate(c_df.iterrows(), start=1):
            data_rows.append([
                str(idx),
                str(row['Register Number']),
                str(row['Name']),
                str(row['Department']),
            ])

        generate_pdf_table(pdf, headers, data_rows, col_widths, alignments)
        pdf_path = os.path.join(COURSE_WISE_PDF_DIR, f"{course_code}.pdf")
        pdf.output(pdf_path)
        print(f"  ✓ {course_code}.pdf ({count} students)")


def generate_department_wise(df):
    os.makedirs(DEPT_WISE_DIR, exist_ok=True)
    os.makedirs(DEPT_WISE_PDF_DIR, exist_ok=True)

    depts = df['Department'].unique()
    headers = ['Sl. No.', 'Register Number', 'Name', 'Allotted Course Code', 'Offering Department']
    col_widths = [16, 32, 60, 38, 40] # sum = 186 mm
    alignments = ('C', 'C', 'L', 'C', 'L')

    print(f"\nGenerating Department-Wise PDFs for {len(depts)} departments...")
    for dept_name in sorted(depts):
        d_df = df[df['Department'] == dept_name].copy()
        count = len(d_df)

        # Sort by register number or name
        d_df = d_df.sort_values(by=['Register Number', 'Name'])

        # Save CSV (without Marks or Preference)
        export_df = d_df[['Register Number', 'Name', 'Allotted Course Code', 'Offering Department']].copy()
        export_df.insert(0, 'Sl. No.', range(1, count + 1))
        safe_dept_name = dept_name.replace('/', '_')
        csv_path = os.path.join(DEPT_WISE_DIR, f"{safe_dept_name}.csv")
        export_df.to_csv(csv_path, index=False)

        # Save PDF (without Marks or Preference)
        title = f"Department: {dept_name}"
        subtitle = f"Students Allotted to Other Departments: {count}"
        pdf = CustomPDF(title, subtitle)
        pdf.add_page()

        data_rows = []
        for idx, (_, row) in enumerate(d_df.iterrows(), start=1):
            data_rows.append([
                str(idx),
                str(row['Register Number']),
                str(row['Name']),
                str(row['Allotted Course Code']),
                str(row['Offering Department']),
            ])

        generate_pdf_table(pdf, headers, data_rows, col_widths, alignments)
        pdf_path = os.path.join(DEPT_WISE_PDF_DIR, f"{safe_dept_name}.pdf")
        pdf.output(pdf_path)
        print(f"  ✓ {safe_dept_name}.pdf ({count} students)")


def main():
    if not os.path.exists(ALLOTMENT_CSV):
        print(f"Error: {ALLOTMENT_CSV} does not exist.")
        sys.exit(1)

    df = pd.read_csv(ALLOTMENT_CSV)
    print(f"Loaded {len(df)} total allotment rows.")

    # Rule: Don't include those who are allotted their own department
    filtered_df = df[df['Department'] != df['Offering Department']].copy()
    excluded_count = len(df) - len(filtered_df)
    print(f"Filtered out {excluded_count} students allotted to their own department.")
    print(f"Remaining students for publication: {len(filtered_df)}\n")

    generate_course_wise(filtered_df)
    generate_department_wise(filtered_df)
    print("\nAll Course-Wise and Department-Wise PDFs generated successfully!")


if __name__ == '__main__':
    main()
