import sys
import os

# Add parent directory to python path for importing modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from allotment_engine import execute_allotment
from publishing_engine import publish_all

def main():
    sem1_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Run Allotment Engine
    execute_allotment(sem1_dir)
    
    # Run Publishing Engine
    publish_all(sem1_dir)

if __name__ == '__main__':
    main()
