import os
import sys
import csv
from fpdf import FPDF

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
        
    # Calculate column widths
    pdf.set_font("helvetica", size=10)
    col_widths = []
    for col_idx in range(len(reader[0])):
        max_w = max(pdf.get_string_width(str(row[col_idx])) for row in reader if len(row) > col_idx)
        col_widths.append(max_w + 6) # Add padding
        
    # Scale widths if they exceed page width
    epw = pdf.epw
    total_w = sum(col_widths)
    if total_w > epw:
        scale = epw / total_w
        col_widths = [w * scale for w in col_widths]
    else:
        # Distribute remaining space evenly
        extra = (epw - total_w) / len(col_widths)
        col_widths = [w + extra for w in col_widths]
        
    with pdf.table(col_widths=col_widths, text_align="L") as table:
        for data_row in reader:
            row = table.row()
            for datum in data_row:
                row.cell(str(datum))
                
    pdf.output(pdf_path)

def main():
    base_dir = sys.argv[1] if len(sys.argv) > 1 else 'Second allotment.'
    
    dirs_to_convert = [
        ('Course Wise', 'Course_Wise_PDFs', 'Allotment for Course: '),
        ('Department Wise', 'Department_Wise_PDFs', 'Allotment for Department: ')
    ]
    
    pub_dir = os.path.join(base_dir, 'Published') if os.path.exists(os.path.join(base_dir, 'Published')) else base_dir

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
                print(f"Generating {pdf_file}...")
                create_pdf_from_csv(csv_file, pdf_file, title, add_sl_no=True)
                
    simple_summary_csv = os.path.join(pub_dir, 'allotment_summary_simple.csv')
    simple_summary_pdf = os.path.join(pub_dir, 'allotment_summary_simple.pdf')
    if os.path.exists(simple_summary_csv):
        print(f"Generating {simple_summary_pdf}...")
        create_pdf_from_csv(simple_summary_csv, simple_summary_pdf, "Allotment Summary", add_sl_no=True)

    public_results_csv = os.path.join(pub_dir, 'allotment_results_public.csv')
    public_results_pdf = os.path.join(pub_dir, 'allotment_results_public.pdf')
    if os.path.exists(public_results_csv):
        print(f"Generating {public_results_pdf}...")
        create_pdf_from_csv(public_results_csv, public_results_pdf, "Allotment Public Results", add_sl_no=True)

if __name__ == '__main__':
    main()
