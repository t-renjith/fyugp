import os
import sys
import csv
from fpdf import FPDF

def write_public_results(results_csv, public_csv):
    if not os.path.exists(results_csv):
        print(f"Error: {results_csv} not found.")
        return
    fieldnames = [
        'Admission Number', 'Name', 'Dept',
        'MDC Allotted Code',
        'Minor 1 Allotted Code',
        'Minor 2 Allotted Code'
    ]
    with open(results_csv, mode='r', encoding='utf-8') as f_in:
        reader = csv.DictReader(f_in)
        with open(public_csv, mode='w', encoding='utf-8', newline='') as f_out:
            writer = csv.DictWriter(f_out, fieldnames=fieldnames)
            writer.writeheader()
            for row in reader:
                writer.writerow({
                    'Admission Number': row['Admission Number'],
                    'Name': row['Name'],
                    'Dept': row['Dept'],
                    'MDC Allotted Code': row['MDC Allotted Code'],
                    'Minor 1 Allotted Code': row['Minor 1 Allotted Code'],
                    'Minor 2 Allotted Code': row['Minor 2 Allotted Code']
                })
    print(f"Published public results to {public_csv}")

def write_simple_summary(summary_csv, simple_summary_csv):
    if not os.path.exists(summary_csv):
        print(f"Error: {summary_csv} not found.")
        return
    fieldnames = ['Department', 'Course', 'Code', 'Type', 'Total Capacity', 'Total Allocated Seats', 'Remaining Seats']
    with open(summary_csv, mode='r', encoding='utf-8') as f_in:
        reader = csv.DictReader(f_in)
        with open(simple_summary_csv, mode='w', encoding='utf-8', newline='') as f_out:
            writer = csv.DictWriter(f_out, fieldnames=fieldnames)
            writer.writeheader()
            for row in reader:
                writer.writerow({
                    'Department': row['Department'],
                    'Course': row['Course'],
                    'Code': row['Code'],
                    'Type': row['Type'],
                    'Total Capacity': row['Total Capacity'],
                    'Total Allocated Seats': row['Total Allocated Seats'],
                    'Remaining Seats': row['Remaining Seats']
                })
    print(f"Published simple summary to {simple_summary_csv}")

def write_department_wise_results(results_csv, dept_dir):
    if not os.path.exists(results_csv):
        print(f"Error: {results_csv} not found.")
        return
    os.makedirs(dept_dir, exist_ok=True)
    dept_students = {}
    with open(results_csv, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            dept = row['Dept'].replace('/', '_')
            if dept not in dept_students:
                dept_students[dept] = []
            dept_students[dept].append(row)
            
    fieldnames = [
        'Admission Number', 'Name', 'Dept',
        'MDC Allotted Code',
        'Minor 1 Allotted Code',
        'Minor 2 Allotted Code'
    ]
    
    for dept, s_list in dept_students.items():
        filename = os.path.join(dept_dir, f"{dept}.csv")
        with open(filename, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for s in s_list:
                writer.writerow({
                    'Admission Number': s['Admission Number'],
                    'Name': s['Name'],
                    'Dept': s['Dept'],
                    'MDC Allotted Code': s['MDC Allotted Code'],
                    'Minor 1 Allotted Code': s['Minor 1 Allotted Code'],
                    'Minor 2 Allotted Code': s['Minor 2 Allotted Code']
                })
    print(f"Published department-wise results to {dept_dir}/")

def write_course_wise_results(results_csv, course_dir):
    if not os.path.exists(results_csv):
        print(f"Error: {results_csv} not found.")
        return
    os.makedirs(course_dir, exist_ok=True)
    course_students = {}
    
    with open(results_csv, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            for col in ['MDC Allotted Code', 'Minor 1 Allotted Code', 'Minor 2 Allotted Code']:
                code = row.get(col, '').strip()
                if code and code != "Not Allotted":
                    if code not in course_students:
                        course_students[code] = []
                    course_students[code].append(row)
                
    fieldnames = ['Admission Number', 'Name', 'Dept']
    
    for code, s_list in course_students.items():
        filename = os.path.join(course_dir, f"{code}.csv")
        with open(filename, mode='w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for s in s_list:
                writer.writerow({
                    'Admission Number': s['Admission Number'],
                    'Name': s['Name'],
                    'Dept': s['Dept']
                })
    print(f"Published course-wise results to {course_dir}/")

def create_pdf_from_csv(csv_path, pdf_path, title, add_sl_no=True):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 10, title, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = list(csv.reader(f))
        
    if not reader:
        return

    if add_sl_no:
        formatted_reader = []
        formatted_reader.append(['Sl. No.'] + reader[0])
        for idx, row in enumerate(reader[1:], start=1):
            formatted_reader.append([str(idx)] + row)
        reader = formatted_reader
        
    pdf.set_font("helvetica", size=10)
    col_widths = []
    for col_idx in range(len(reader[0])):
        max_w = max(pdf.get_string_width(str(row[col_idx])) for row in reader if len(row) > col_idx)
        col_widths.append(max_w + 6)
        
    epw = pdf.epw
    total_w = sum(col_widths)
    if total_w > epw:
        scale = epw / total_w
        col_widths = [w * scale for w in col_widths]
    else:
        extra = (epw - total_w) / len(col_widths)
        col_widths = [w + extra for w in col_widths]
        
    with pdf.table(col_widths=col_widths, text_align="L") as table:
        for data_row in reader:
            row = table.row()
            for datum in data_row:
                row.cell(str(datum))
                
    pdf.output(pdf_path)

def generate_pdf_reports(pub_dir, public_results_title="Allotment Public Results"):
    dirs_to_convert = [
        ('Course Wise', 'Course_Wise_PDFs', 'Allotment for Course: '),
        ('Department Wise', 'Department_Wise_PDFs', 'Allotment for Department: ')
    ]
    
    for src_dir_name, dest_dir_name, title_prefix in dirs_to_convert:
        src_path = os.path.join(pub_dir, src_dir_name)
        dest_path = os.path.join(pub_dir, dest_dir_name)
        
        if not os.path.exists(src_path):
            continue
            
        os.makedirs(dest_path, exist_ok=True)
        
        for file in os.listdir(src_path):
            if file.endswith('.csv'):
                name = file[:-4]
                csv_file = os.path.join(src_path, file)
                pdf_file = os.path.join(dest_path, f"{name}.pdf")
                title = f"{title_prefix}{name}"
                create_pdf_from_csv(csv_file, pdf_file, title, add_sl_no=True)
                
    simple_summary_csv = os.path.join(pub_dir, 'allotment_summary_simple.csv')
    simple_summary_pdf = os.path.join(pub_dir, 'allotment_summary_simple.pdf')
    if os.path.exists(simple_summary_csv):
        create_pdf_from_csv(simple_summary_csv, simple_summary_pdf, "Allotment Summary", add_sl_no=True)

    public_results_csv = os.path.join(pub_dir, 'allotment_results_public.csv')
    public_results_pdf = os.path.join(pub_dir, 'allotment_results_public.pdf')
    if os.path.exists(public_results_csv):
        create_pdf_from_csv(public_results_csv, public_results_pdf, public_results_title, add_sl_no=True)

    print(f"Generated PDF reports inside {pub_dir}/")

def publish_all(target_dir):
    print(f"--- Publishing Engine running for '{target_dir}' ---")
    results_csv = os.path.join(target_dir, 'allotment_results.csv')
    summary_csv = os.path.join(target_dir, 'allotment_summary.csv')

    pub_dir = os.path.join(target_dir, 'Published')
    os.makedirs(pub_dir, exist_ok=True)

    public_csv = os.path.join(pub_dir, 'allotment_results_public.csv')
    simple_summary_csv = os.path.join(pub_dir, 'allotment_summary_simple.csv')
    dept_dir = os.path.join(pub_dir, 'Department Wise')
    course_dir = os.path.join(pub_dir, 'Course Wise')

    write_public_results(results_csv, public_csv)
    write_simple_summary(summary_csv, simple_summary_csv)
    write_department_wise_results(results_csv, dept_dir)
    write_course_wise_results(results_csv, course_dir)
    generate_pdf_reports(pub_dir)

    print(f"--- Publishing Completed. All public files are in '{pub_dir}/' ---\n")

def main():
    target_dir = sys.argv[1] if len(sys.argv) > 1 else 'Second allotment.'
    publish_all(target_dir)

if __name__ == '__main__':
    main()
