import sys
import os

# Add parent directory to python path for importing modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from allotment_engine import execute_allotment
from publishing_engine import publish_all

def main():
    third_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Run Allotment Engine (calculates seats preserving 2nd allotment & outputs allotment_results.csv, allotment_summary.csv)
    execute_allotment(third_dir)
    
    # Run Publishing Engine (generates public CSVs, simple summary, department/course CSVs & PDFs)
    publish_all(third_dir)

if __name__ == '__main__':
    main()
