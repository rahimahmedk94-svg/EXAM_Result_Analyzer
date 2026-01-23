# data_loader.py - UPDATED FOR EXCEL FILES
import pandas as pd
import pyodbc
import numpy as np
from datetime import datetime
import os

class KaggleDataLoader:
    def __init__(self):
        self.conn = self.connect_db()
    
    def connect_db(self):
        """Connect to SQL Server"""
        conn = pyodbc.connect(
            r"Driver={SQL Server};"
            r"Server=DESKTOP-LAOGRBF\SQLEXPRESS;"
            r"Database=StudentExamDB;"
            r"Trusted_Connection=yes;"
        )
        return conn
    
    def clear_existing_data(self):
        """Clear existing data before loading new data. Deletes dependent tables first (e.g., AI_Analysis),
        then child tables, and finally Students. Also reseeds identity columns."""
        cursor = self.conn.cursor()
        
        print("Clearing existing data...")
        
        try:
            # If AI_Analysis exists, delete from it first to avoid FK constraint failures
            try:
                cursor.execute("IF OBJECT_ID('dbo.AI_Analysis','U') IS NOT NULL DELETE FROM AI_Analysis")
                print("Deleted AI_Analysis (if present)")
            except Exception as inner_e:
                print(f"Warning: failed to clear AI_Analysis: {inner_e}")

            # Delete exam results (child of Students)
            try:
                cursor.execute("DELETE FROM ExamResults")
                print("Deleted ExamResults")
            except Exception as inner_e:
                print(f"Warning: failed to clear ExamResults: {inner_e}")

            # Finally delete students
            try:
                cursor.execute("DELETE FROM Students")
                print("Deleted Students")
            except Exception as inner_e:
                print(f"Warning: failed to clear Students: {inner_e}")

            # Reset identity columns safely if tables exist
            try:
                cursor.execute("IF OBJECT_ID('dbo.Students','U') IS NOT NULL DBCC CHECKIDENT ('Students', RESEED, 0)")
                cursor.execute("IF OBJECT_ID('dbo.ExamResults','U') IS NOT NULL DBCC CHECKIDENT ('ExamResults', RESEED, 0)")
                cursor.execute("IF OBJECT_ID('dbo.AI_Analysis','U') IS NOT NULL DBCC CHECKIDENT ('AI_Analysis', RESEED, 0)")
                print("Reseeded identity columns where applicable")
            except Exception as inner_e:
                print(f"Warning: reseed failed: {inner_e}")

            self.conn.commit()
            print("Existing data cleared successfully")
            return True
        except Exception as e:
            print(f"Error clearing data: {e}")
            self.conn.rollback()
            return False
    
    def load_kaggle_data(self, file_path):
        """Load Kaggle dataset into SQL Server"""
        print("Loading Kaggle dataset...")
        
        # Check if file exists
        if not os.path.exists(file_path):
            print(f"ERROR: File not found: {file_path}")
            return 0
        
        # Check if data already exists
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM Students")
        existing_count = cursor.fetchone()[0]
        
        if existing_count > 0:
            print(f"Database already contains {existing_count} students.")
            print("Clearing existing data to avoid duplicate key error...")
            if not self.clear_existing_data():
                print("Failed to clear existing data. Exiting...")
                return 0
        
        # Get file extension
        file_extension = os.path.splitext(file_path)[1].lower()
        print(f"File type: {file_extension}")
        
        try:
            # Read file based on extension
            if file_extension == '.csv':
                df = pd.read_csv(file_path)
            elif file_extension in ['.xlsx', '.xls']:
                df = pd.read_excel(file_path)
            else:
                print(f"ERROR: Unsupported file format: {file_extension}")
                print("Please convert to CSV or Excel format")
                return 0
                
            print(f"Successfully loaded {len(df)} records")
            print(f"Dataset shape: {df.shape}")
            print(f"Columns: {list(df.columns)}")
            
        except Exception as e:
            print(f"Error reading file: {e}")
            return 0
        
        # Verify required columns exist
        required_columns = ['gender', 'race/ethnicity', 'parental level of education', 
                          'lunch', 'test preparation course', 'math score', 
                          'reading score', 'writing score']
        
        missing_cols = [col for col in required_columns if col not in df.columns]
        if missing_cols:
            print(f"Missing columns: {missing_cols}")
            print(f"Available columns: {list(df.columns)}")
            return 0
        
        cursor = self.conn.cursor()
        
        # Insert students
        print("Inserting students into database...")
        for index, row in df.iterrows():
            # Generate student code
            student_code = f"STU-{index+1:04d}"
            
            # Insert student
            cursor.execute("""
                INSERT INTO Students 
                (StudentCode, FullName, Gender, Ethnicity, ParentEducation, LunchType, TestPrep)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, 
            student_code,
            f"Student_{index+1}",
            row['gender'],
            row['race/ethnicity'],
            row['parental level of education'],
            row['lunch'],
            row['test preparation course']
            )
        
        self.conn.commit()
        print(f"Inserted {len(df)} students")
        
        # Get Subject IDs
        cursor.execute("SELECT SubjectID, SubjectName FROM Subjects")
        subjects = cursor.fetchall()
        subject_dict = {name: sid for sid, name in subjects}
        
        # Insert exam results
        print("Inserting exam results...")
        for student_id in range(1, len(df) + 1):
            student_data = df.iloc[student_id - 1]
            
            # Math marks
            cursor.execute("""
                INSERT INTO ExamResults (StudentID, SubjectID, MarksObtained, Percentage)
                VALUES (?, ?, ?, ?)
            """, 
            student_id,
            subject_dict['Mathematics'],
            int(student_data['math score']),
            float(student_data['math score'])
            )
            
            # Reading marks
            cursor.execute("""
            INSERT INTO ExamResults (StudentID, SubjectID, MarksObtained, Percentage)
            VALUES (?, ?, ?, ?)
            """, 
            student_id,
            subject_dict['Reading'],
            int(student_data['reading score']),      # ✅ ADD int()
            float(student_data['reading score'])     # ✅ ADD float()
            )
            
            # Writing marks
            cursor.execute("""
                INSERT INTO ExamResults (StudentID, SubjectID, MarksObtained, Percentage)
                VALUES (?, ?, ?, ?)
            """, 
            student_id,
            subject_dict['Writing'],
            int(student_data['writing score']),
            float(student_data['writing score'])
            )
        
        self.conn.commit()
        print("All data loaded successfully!")
        
        # Update grades
        self.update_grades()
        
        return len(df)
    
    def update_grades(self):
        """Update grades based on marks"""
        cursor = self.conn.cursor()
        
        cursor.execute("SELECT ResultID, Percentage FROM ExamResults")
        results = cursor.fetchall()
        
        for result_id, percentage in results:
            if percentage >= 90:
                grade = 'A+'
            elif percentage >= 80:
                grade = 'A'
            elif percentage >= 70:
                grade = 'B'
            elif percentage >= 60:
                grade = 'C'
            elif percentage >= 50:
                grade = 'D'
            else:
                grade = 'F'
            
            cursor.execute("UPDATE ExamResults SET Grade = ? WHERE ResultID = ?", grade, result_id)
        
        self.conn.commit()
        print("Grades updated!")
    
    def show_statistics(self):
        """Show dataset statistics"""
        cursor = self.conn.cursor()
        
        # Count students
        cursor.execute("SELECT COUNT(*) FROM Students")
        total_students = cursor.fetchone()[0]
        
        if total_students == 0:
            print("\nNo student data found in database.")
            return
        
        # Average scores
        cursor.execute("SELECT AVG(MarksObtained) FROM ExamResults")
        avg_score_result = cursor.fetchone()[0]
        avg_score = avg_score_result if avg_score_result is not None else 0
        
        print("\nDATABASE STATISTICS:")
        print(f"Total Students: {total_students}")
        print(f"Average Score: {avg_score:.2f}%")
        
        # Subject-wise average
        cursor.execute("""
            SELECT s.SubjectName, AVG(e.MarksObtained) as AvgMarks
            FROM ExamResults e
            JOIN Subjects s ON e.SubjectID = s.SubjectID
            GROUP BY s.SubjectName
        """)
        
        print("\nSUBJECT-WISE AVERAGE:")
        subject_results = cursor.fetchall()
        if subject_results:
            for row in subject_results:
                avg_marks = row[1] if row[1] is not None else 0
                print(f"  {row[0]}: {avg_marks:.2f}%")
        else:
            print("  No subject data available")
        
        # Grade distribution
        cursor.execute("""
            SELECT Grade, COUNT(*) as Count
            FROM ExamResults
            WHERE Grade IS NOT NULL
            GROUP BY Grade
            ORDER BY Grade
        """)
        
        print("\nGRADE DISTRIBUTION:")
        grade_results = cursor.fetchall()
        if grade_results:
            for row in grade_results:
                print(f"  {row[0]}: {row[1]} students")
        else:
            print("  No grade data available")

# Run this script
if __name__ == "__main__":
    loader = KaggleDataLoader()
    
    # Just pass the file path as a string
    file_path = r"c:\Users\Rahim\Desktop\Exam_Result_Analyzer\StudentsPerformance.xlrd.xlsx"
    
    try:
        count = loader.load_kaggle_data(file_path)
        if count > 0:
            loader.show_statistics()
    except Exception as e:
        print(f"Error: {e}")