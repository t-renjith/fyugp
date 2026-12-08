import csv
import os
import math

def update_capacities():
    data_dir = 'SEM 1 Allotment'
    capacity_file = os.path.join(data_dir, 'capacity.csv')
    
    # Read existing capacities
    courses = []
    with open(capacity_file, mode='r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            courses.append(row)
            
    # Define percentages
    # Total = 100%
    pct = {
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
        'SEBC LC': 0.01
    }
    
    categories = list(pct.keys())
    
    fieldnames = ['Department', 'Code', 'Course', 'Type', 'Total Capacity'] + categories
    
    with open(capacity_file, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for course in courses:
            total_cap = int(course.get('Total Capacity', course.get('Capacity', 0)))
            
            row = {
                'Department': course.get('Department', course.get('Dept')),
                'Code': course.get('Code'),
                'Course': course.get('Course'),
                'Type': course.get('Type'),
                'Total Capacity': total_cap
            }
            
            allocated_seats = 0
            # Calculate seats for all categories EXCEPT General first
            for cat in categories:
                if cat == 'General':
                    continue
                seats = int(math.floor((total_cap * pct[cat]) + 0.5))
                row[cat] = seats
                allocated_seats += seats
                
            # Assign remaining seats to General to ensure sum equals Total Capacity
            general_seats = total_cap - allocated_seats
            # Ensure General doesn't go negative in edge cases
            if general_seats < 0:
                general_seats = 0
                
            row['General'] = general_seats
            
            writer.writerow(row)
            
    print(f"Successfully updated {capacity_file} with category capacities.")

if __name__ == '__main__':
    update_capacities()
