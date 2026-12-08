import csv
import os
import sys

PARENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PARENT_DIR not in sys.path:
    sys.path.append(PARENT_DIR)

from publishing_engine import (
    write_department_wise_results,
    write_course_wise_results,
    generate_pdf_reports,
    create_pdf_from_csv
)

def generate_allotment_summary(capacity_file, public_results_file, summary_csv, simple_summary_csv):
    courses = []
    course_map = {}
    
    with open(capacity_file, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            row = {k.strip(): v.strip() for k, v in row.items() if k is not None}
            code = row.get('Code')
            if not code:
                continue
            cinfo = {
                'Department': row['Department'],
                'Course': row['Course'],
                'Code': code,
                'Type': row['Type'],
                'Total Capacity': int(row['Total Capacity']),
                'Total Allocated Seats': 0
            }
            courses.append(cinfo)
            course_map[code] = cinfo

    with open(public_results_file, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            for col in ['MDC Allotted Code', 'Minor 1 Allotted Code', 'Minor 2 Allotted Code']:
                code = row.get(col, '').strip()
                if code and code != 'Not Allotted' and code in course_map:
                    course_map[code]['Total Allocated Seats'] += 1

    fieldnames = ['Department', 'Course', 'Code', 'Type', 'Total Capacity', 'Total Allocated Seats', 'Remaining Seats']
    
    # Write simple summary CSV
    with open(simple_summary_csv, mode='w', encoding='utf-8', newline='') as f_out:
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        writer.writeheader()
        for c in courses:
            tot_cap = c['Total Capacity']
            tot_alloc = c['Total Allocated Seats']
            writer.writerow({
                'Department': c['Department'],
                'Course': c['Course'],
                'Code': c['Code'],
                'Type': c['Type'],
                'Total Capacity': tot_cap,
                'Total Allocated Seats': tot_alloc,
                'Remaining Seats': tot_cap - tot_alloc
            })
            
    # Write summary CSV
    with open(summary_csv, mode='w', encoding='utf-8', newline='') as f_out:
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        writer.writeheader()
        for c in courses:
            tot_cap = c['Total Capacity']
            tot_alloc = c['Total Allocated Seats']
            writer.writerow({
                'Department': c['Department'],
                'Course': c['Course'],
                'Code': c['Code'],
                'Type': c['Type'],
                'Total Capacity': tot_cap,
                'Total Allocated Seats': tot_alloc,
                'Remaining Seats': tot_cap - tot_alloc
            })

    print(f"Generated summary files: {simple_summary_csv} and {summary_csv}")

def main():
    final_dir = os.path.dirname(os.path.abspath(__file__))
    public_results_csv = os.path.join(final_dir, 'allotment_results_public.csv')
    capacity_file = os.path.join(final_dir, 'capacity.csv')
    if not os.path.exists(capacity_file):
        capacity_file = os.path.join(PARENT_DIR, 'SEM 1 Allotment', 'capacity.csv')

    if not os.path.exists(public_results_csv):
        print(f"Error: {public_results_csv} not found.")
        sys.exit(1)

    pub_dir = os.path.join(final_dir, 'Published')
    os.makedirs(pub_dir, exist_ok=True)

    pub_results_csv = os.path.join(pub_dir, 'allotment_results_public.csv')
    summary_csv = os.path.join(final_dir, 'allotment_summary.csv')
    simple_summary_csv = os.path.join(pub_dir, 'allotment_summary_simple.csv')
    dept_dir = os.path.join(pub_dir, 'Department Wise')
    course_dir = os.path.join(pub_dir, 'Course Wise')

    # Copy / save public results into Published directory
    with open(public_results_csv, 'r', encoding='utf-8') as f_in:
        content = f_in.read()
    with open(pub_results_csv, 'w', encoding='utf-8') as f_out:
        f_out.write(content)

    print("--- Generating Final Allotment Summary ---")
    generate_allotment_summary(capacity_file, public_results_csv, summary_csv, simple_summary_csv)

    # Clean up output directories to prevent stale files from lingering
    for sub in [dept_dir, course_dir, os.path.join(pub_dir, 'Department_Wise_PDFs'), os.path.join(pub_dir, 'Course_Wise_PDFs')]:
        if os.path.exists(sub):
            for f in os.listdir(sub):
                if f.endswith('.csv') or f.endswith('.pdf'):
                    os.remove(os.path.join(sub, f))

    print("--- Generating Department-Wise Results ---")
    write_department_wise_results(public_results_csv, dept_dir)

    print("--- Generating Course-Wise Results ---")
    write_course_wise_results(public_results_csv, course_dir)

    print("--- Generating PDF Reports ---")
    generate_pdf_reports(pub_dir, public_results_title="Final Allotment Public Results")

    print(f"--- Final Allotment Processing Completed! All published files are in '{pub_dir}/' ---\n")

if __name__ == '__main__':
    main()
