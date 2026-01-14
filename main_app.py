# app.py - FIXED VERSION (PREVENTS MULTIPLE WINDOWS)
import matplotlib
matplotlib.use('TkAgg')  # Must be FIRST
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import pandas as pd
import pyodbc
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from gemini_advisor import GeminiAdvisor

GEMINI_MODEL = 'models/gemini-2.5-flash'

class ExamAnalyzerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AI-Powered Exam Analyzer")
        self.root.geometry("1300x750")
        self.root.configure(bg="#f0f8ff")
        
        # Track open windows
        self.chart_window = None
        self.compare_window = None
        self.stats_window = None
        
        self.db = self.connect_database()
        self.ai = GeminiAdvisor()
        
        if not self.db:
            messagebox.showerror("Error", "Cannot connect to database!")
            self.root.destroy()
            return
        
        self.setup_ui()
        self.check_database_data()
    
    def connect_database(self):
        """Connect to SQL Server"""
        try:
            conn = pyodbc.connect(
                r"Driver={SQL Server};"
                r"Server=DESKTOP-LAOGRBF\SQLEXPRESS;"
                r"Database=StudentExamDB;"
                r"Trusted_Connection=yes;"
            )
            return conn
        except Exception as e:
            messagebox.showerror("Database Error", str(e))
            return None
    
    def check_database_data(self):
        """Check if data exists in database"""
        try:
            cursor = self.db.cursor()
            cursor.execute("SELECT COUNT(*) FROM Students")
            student_count = cursor.fetchone()[0]
            
            if student_count == 0:
                messagebox.showinfo("No Data", 
                    "Database is empty. Please load data using the 'Load Kaggle Data' option "
                    "in data_loader.py first.\n\n"
                    "Run: python data_loader.py"
                )
                self.root.title("AI Exam Analyzer - No Data")
            else:
                self.load_students()
                self.root.title(f"AI Exam Analyzer - {student_count} Students")
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to check data: {str(e)}")
    
    def setup_ui(self):
        """Setup user interface"""
        # Header
        header = tk.Frame(self.root, bg="#2c3e50", height=100)
        header.pack(fill=tk.X)
        
        tk.Label(header, text="AI-POWERED EXAM ANALYZER", 
                font=("Arial", 26, "bold"), bg="#2c3e50", fg="white").pack(pady=10)
        
        tk.Label(header, text="Student Performance Analysis System", 
                font=("Arial", 12), bg="#2c3e50", fg="#ecf0f1").pack()
        
        # Main container
        main_container = tk.Frame(self.root, bg="#ecf0f1")
        main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # Left Panel - Student Selection
        left_panel = tk.LabelFrame(main_container, text="STUDENT SELECTION", 
                                  font=("Arial", 12, "bold"), bg="white")
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        # Right Panel - AI Analysis
        right_panel = tk.LabelFrame(main_container, text="AI ANALYSIS", 
                                   font=("Arial", 12, "bold"), bg="white")
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(10, 0))
        
        # ========= LEFT PANEL =========
        tk.Label(left_panel, text="Select Student:", 
                font=("Arial", 11, "bold"), bg="white").pack(pady=(15, 5))
        
        self.student_combo = ttk.Combobox(left_panel, font=("Arial", 11), 
                                         state="readonly", width=30)
        self.student_combo.pack(pady=5, padx=20)
        self.student_combo.bind("<<ComboboxSelected>>", self.on_student_select)
        
        # Refresh button
        refresh_btn = tk.Button(left_panel, text="🔄 Refresh List", 
                              command=self.load_students,
                              font=("Arial", 10), bg="#f39c12", fg="white",
                              padx=10, pady=5)
        refresh_btn.pack(pady=5)
        
        # Moved Analyze button to top
        tk.Button(left_panel, text="ANALYZE WITH AI", 
                 command=self.analyze_student,
                 font=("Arial", 12, "bold"), bg="#3498db", fg="white",
                 padx=20, pady=10).pack(pady=15)
        
        info_frame = tk.LabelFrame(left_panel, text="Student Information", 
                                  font=("Arial", 11, "bold"), bg="white")
        info_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)
        
        self.info_text = scrolledtext.ScrolledText(info_frame, 
                                                  height=8, 
                                                  font=("Arial", 10))
        self.info_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        marks_frame = tk.LabelFrame(left_panel, text="Subject Marks", 
                                   font=("Arial", 11, "bold"), bg="white")
        marks_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))
        
        columns = ("Subject", "Marks", "Grade", "Status")
        self.marks_tree = ttk.Treeview(marks_frame, columns=columns, 
                                       show="headings", height=6)
        
        for col in columns:
            self.marks_tree.heading(col, text=col)
            self.marks_tree.column(col, width=120)
        
        scrollbar = ttk.Scrollbar(marks_frame, orient=tk.VERTICAL, 
                                 command=self.marks_tree.yview)
        self.marks_tree.configure(yscrollcommand=scrollbar.set)
        
        self.marks_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # ========= RIGHT PANEL =========
        # Performance summary at top
        summary_frame = tk.LabelFrame(right_panel, text="PERFORMANCE SUMMARY", 
                                     font=("Arial", 12, "bold"), bg="white")
        summary_frame.pack(fill=tk.X, padx=20, pady=(0, 15))
        
        self.summary_vars = {}
        labels = ["Average Score", "Performance", "Weak Subjects", "Strong Subjects"]
        
        for i, label in enumerate(labels):
            frame = tk.Frame(summary_frame, bg="white")
            frame.grid(row=i//2, column=i%2, padx=15, pady=10, sticky="w")
            
            tk.Label(frame, text=label + ":", font=("Arial", 10), 
                    bg="white", fg="#7f8c8d").pack(anchor="w")
            
            var = tk.StringVar(value="N/A")
            tk.Label(frame, textvariable=var, font=("Arial", 12, "bold"), 
                    bg="white", fg="#2c3e50").pack(anchor="w")
            self.summary_vars[label] = var
        
        # AI Recommendations section
        advice_frame = tk.LabelFrame(right_panel, text="AI RECOMMENDATIONS", 
                                    font=("Arial", 12, "bold"), bg="white")
        advice_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 15))
        
        self.advice_text = scrolledtext.ScrolledText(advice_frame, 
                                                    font=("Arial", 10),
                                                    wrap=tk.WORD,
                                                    height=12)
        self.advice_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Action buttons section - MOVED TO RIGHT PANEL
        action_frame = tk.LabelFrame(right_panel, text="ACTIONS", 
                                    font=("Arial", 12, "bold"), bg="white")
        action_frame.pack(fill=tk.X, padx=20, pady=(0, 15))
        
        # Create two rows of buttons
        row1_frame = tk.Frame(action_frame, bg="white")
        row1_frame.pack(fill=tk.X, pady=(10, 5))
        
        row2_frame = tk.Frame(action_frame, bg="white")
        row2_frame.pack(fill=tk.X, pady=(5, 10))
        
        # Row 1 buttons
        chart_btn = tk.Button(row1_frame, text="📊 SHOW CHART", 
                             command=self.show_chart_simple,
                             font=("Arial", 11, "bold"), bg="#9b59b6", fg="white",
                             padx=25, pady=12)
        chart_btn.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        save_btn = tk.Button(row1_frame, text="💾 SAVE REPORT", 
                            command=self.save_report,
                            font=("Arial", 11, "bold"), bg="#27ae60", fg="white",
                            padx=25, pady=12)
        save_btn.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        # Row 2 buttons
        compare_btn = tk.Button(row2_frame, text="📈 COMPARE STUDENTS", 
                               command=self.compare_students,
                               font=("Arial", 11, "bold"), bg="#3498db", fg="white",
                               padx=20, pady=12)
        compare_btn.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        stats_btn = tk.Button(row2_frame, text="📊 STATISTICS", 
                             command=self.show_statistics,
                             font=("Arial", 11, "bold"), bg="#f39c12", fg="white",
                             padx=20, pady=12)
        stats_btn.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
    
    def load_students(self):
        """Load students from database"""
        try:
            query = """
            SELECT StudentID, FullName, Gender, Ethnicity 
            FROM Students 
            ORDER BY CAST(StudentID AS INT)
            """
            df = pd.read_sql(query, self.db)
            
            if not df.empty:
                student_list = [f"{row['StudentID']} - {row['FullName']}" 
                               for _, row in df.iterrows()]
                
                # Sort by numeric ID
                student_list.sort(key=lambda x: int(x.split(' - ')[0]))
                
                self.student_combo['values'] = student_list
                if student_list:
                    self.student_combo.current(0)
                    self.on_student_select()
                    
                self.root.title(f"AI Exam Analyzer - {len(student_list)} Students")
                
            else:
                self.student_combo['values'] = []
                self.info_text.delete(1.0, tk.END)
                self.info_text.insert(1.0, "No students found in database.\n\nRun data_loader.py to load student data.")
                self.root.title("AI Exam Analyzer - No Data")
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load students: {str(e)}")
    
    def on_student_select(self, event=None):
        """When student is selected"""
        if self.student_combo.get():
            try:
                student_id = int(self.student_combo.get().split(" - ")[0])
                self.load_student_details(student_id)
                self.load_student_marks(student_id)
            except Exception as e:
                print(f"Error in student selection: {e}")
    
    def load_student_details(self, student_id):
        """Load student details"""
        try:
            query = f"""
            SELECT 
                s.FullName, s.Gender, s.Ethnicity, 
                s.ParentEducation, s.LunchType, s.TestPrep,
                s.EnrollmentDate
            FROM Students s
            WHERE s.StudentID = {student_id}
            """
            
            df = pd.read_sql(query, self.db)
            
            if not df.empty:
                student = df.iloc[0]
                
                enrollment_date = student['EnrollmentDate']
                if enrollment_date is not None and not pd.isna(enrollment_date):
                    if hasattr(enrollment_date, 'strftime'):
                        date_str = enrollment_date.strftime('%Y-%m-%d')
                    else:
                        try:
                            date_str = str(enrollment_date).split()[0]
                        except:
                            date_str = str(enrollment_date)[:10]
                else:
                    date_str = 'N/A'
                
                stats_query = f"""
                SELECT 
                    COUNT(e.ResultID) as SubjectsTaken,
                    AVG(e.MarksObtained) as AverageMarks
                FROM ExamResults e
                WHERE e.StudentID = {student_id}
                """
                
                stats_df = pd.read_sql(stats_query, self.db)
                
                subjects_taken = 0
                average_marks = 0
                
                if not stats_df.empty:
                    subjects_taken = stats_df.iloc[0]['SubjectsTaken'] or 0
                    avg_val = stats_df.iloc[0]['AverageMarks']
                    if avg_val is not None:
                        average_marks = float(avg_val)
                
                details = f"""STUDENT PROFILE:
Name: {student['FullName']}
Gender: {student['Gender']}
Ethnicity: {student['Ethnicity']}
Parent Education: {student['ParentEducation']}
Lunch Type: {student['LunchType']}
Test Preparation: {student['TestPrep']}
Enrollment Date: {date_str}
Subjects Taken: {subjects_taken}
Average Marks: {average_marks:.1f}%"""
                
                self.info_text.delete(1.0, tk.END)
                self.info_text.insert(1.0, details)
            else:
                self.info_text.delete(1.0, tk.END)
                self.info_text.insert(1.0, "Student not found.")
                
        except Exception as e:
            self.info_text.delete(1.0, tk.END)
            self.info_text.insert(1.0, f"Error: {str(e)}")
    
    def load_student_marks(self, student_id):
        """Load student marks"""
        try:
            for item in self.marks_tree.get_children():
                self.marks_tree.delete(item)
            
            query = f"""
            SELECT sub.SubjectName, e.MarksObtained, e.Grade
            FROM ExamResults e
            JOIN Subjects sub ON e.SubjectID = sub.SubjectID
            WHERE e.StudentID = {student_id}
            ORDER BY sub.SubjectName
            """
            
            df = pd.read_sql(query, self.db)
            
            if not df.empty:
                for _, row in df.iterrows():
                    status = "Pass" if row['MarksObtained'] >= 50 else "Fail"
                    self.marks_tree.insert("", tk.END, values=(
                        row['SubjectName'],
                        f"{row['MarksObtained']}",
                        row['Grade'],
                        status
                    ))
        except Exception as e:
            print(f"Error loading marks: {e}")
    
    def analyze_student(self):
        """Analyze student with AI"""
        if not self.student_combo.get():
            messagebox.showwarning("Warning", "Please select a student first!")
            return
        
        try:
            student_id = int(self.student_combo.get().split(" - ")[0])
            student_name = self.student_combo.get().split(" - ")[1]
            
            analysis = self.ai.analyze_student(student_id, self.db)
            
            if analysis.get('status') == 'error':
                messagebox.showerror("Analysis Error", analysis.get('error', 'Unknown error'))
                return
            
            self.update_analysis_display(analysis)
            
            # Try to save, but don't fail if it doesn't work
            try:
                self.ai.save_analysis(student_id, analysis, self.db)
            except Exception as save_error:
                print(f"Note: Could not save to database: {save_error}")
                # Continue anyway
            
            messagebox.showinfo("Success", "Analysis completed successfully!")
            
        except Exception as e:
            messagebox.showerror("Error", f"Analysis failed: {str(e)}")
    
    def update_analysis_display(self, analysis):
        """Update UI with analysis results"""
        self.summary_vars["Average Score"].set(f"{analysis['average_score']:.1f}%")
        self.summary_vars["Performance"].set(analysis['performance_category'])
        self.summary_vars["Weak Subjects"].set(
            ', '.join(analysis['weak_subjects']) if analysis['weak_subjects'] else 'None'
        )
        self.summary_vars["Strong Subjects"].set(
            ', '.join(analysis['strong_subjects']) if analysis['strong_subjects'] else 'None'
        )
        
        self.advice_text.delete(1.0, tk.END)
        advice = analysis.get('ai_advice', '')
        # Append source info so user can see whether Gemini was used
        source = analysis.get('ai_source', 'local')
        advice += f"\n\n[AI source: {source.upper()}]"
        self.advice_text.insert(1.0, advice)
    
    def show_chart_simple(self):
        """Simple working chart - FIXED to prevent multiple windows"""
        if not self.student_combo.get():
            messagebox.showwarning("Warning", "Select a student first!")
            return
        
        # Check if chart window already exists and is open
        if self.chart_window is not None and self.chart_window.winfo_exists():
            # Bring existing window to front
            self.chart_window.lift()
            self.chart_window.focus_force()
            return
        
        try:
            student_id = int(self.student_combo.get().split(" - ")[0])
            student_name = self.student_combo.get().split(" - ")[1]
            
            query = f"""
            SELECT sub.SubjectName, e.MarksObtained
            FROM ExamResults e
            JOIN Subjects sub ON e.SubjectID = sub.SubjectID
            WHERE e.StudentID = {student_id}
            ORDER BY sub.SubjectName
            """
            
            df = pd.read_sql(query, self.db)
            
            if df.empty:
                messagebox.showinfo("No Data", "No marks found for this student")
                return
            
            # Create chart window
            self.chart_window = tk.Toplevel(self.root)
            self.chart_window.title(f"Performance Chart - {student_name}")
            self.chart_window.geometry("800x600")
            self.chart_window.configure(bg='white')
            
            # Handle window close event
            self.chart_window.protocol("WM_DELETE_WINDOW", self.close_chart_window)
            
            # Create figure
            fig, ax = plt.subplots(figsize=(10, 6), facecolor='#f5f5f5')
            
            # Simple bar chart
            subjects = df['SubjectName'].tolist()
            marks = df['MarksObtained'].tolist()
            
            # Color based on performance
            colors = []
            for mark in marks:
                if mark >= 80:
                    colors.append('#2ecc71')  # Green for excellent
                elif mark >= 60:
                    colors.append('#3498db')  # Blue for good
                elif mark >= 50:
                    colors.append('#f39c12')  # Orange for average
                else:
                    colors.append('#e74c3c')  # Red for fail
            
            bars = ax.bar(subjects, marks, color=colors, edgecolor='black', linewidth=1.5)
            ax.set_ylabel('Marks (%)', fontsize=12, fontweight='bold')
            ax.set_xlabel('Subjects', fontsize=12, fontweight='bold')
            ax.set_title(f'{student_name} - Subject Performance', 
                        fontsize=14, fontweight='bold', pad=20)
            ax.set_ylim(0, 105)
            ax.grid(True, linestyle='--', alpha=0.3, axis='y')
            
            # Add labels on bars
            for bar in bars:
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height + 1,
                       f'{height}%', ha='center', va='bottom', 
                       fontweight='bold', fontsize=10)
            
            # Add average line
            avg = sum(marks) / len(marks)
            ax.axhline(y=avg, color='red', linestyle='--', linewidth=2, 
                      label=f'Average: {avg:.1f}%')
            ax.axhline(y=50, color='green', linestyle=':', linewidth=2, 
                      label='Passing (50%)')
            ax.legend(loc='upper right', fontsize=10)
            
            plt.tight_layout()
            
            # Embed chart
            canvas = FigureCanvasTkAgg(fig, self.chart_window)
            canvas.draw()
            canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            
            # Add close button at bottom
            button_frame = tk.Frame(self.chart_window, bg='white')
            button_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=10)
            
            tk.Button(button_frame, text="Close", 
                     command=self.close_chart_window,
                     bg="#e74c3c", fg="white", font=("Arial", 10, "bold"),
                     padx=20, pady=8).pack(pady=10)
            
        except Exception as e:
            messagebox.showerror("Chart Error", f"Cannot display chart:\n{str(e)}")
            self.chart_window = None
    
    def close_chart_window(self):
        """Close chart window properly"""
        if self.chart_window:
            self.chart_window.destroy()
            self.chart_window = None
    
    def save_report(self):
        """Save analysis report"""
        if not self.student_combo.get():
            messagebox.showwarning("Warning", "Select a student first!")
            return
        
        student_name = self.student_combo.get().split(" - ")[1]
        
        try:
            report = "="*60 + "\n"
            report += "AI EXAM ANALYSIS REPORT\n"
            report += "="*60 + "\n\n"
            
            report += "PERFORMANCE SUMMARY:\n"
            report += "-"*40 + "\n"
            for label, var in self.summary_vars.items():
                report += f"{label}: {var.get()}\n"
            
            report += "\n" + "="*60 + "\n"
            report += "AI RECOMMENDATIONS:\n"
            report += "="*60 + "\n"
            report += self.advice_text.get(1.0, tk.END)
            
            filename = f"Report_{student_name.replace(' ', '_')}.txt"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(report)
            
            messagebox.showinfo("Saved", f"Report saved as: {filename}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save: {str(e)}")
    
    def compare_students(self):
        """Compare multiple students - FIXED to prevent multiple windows"""
        # Check if compare window already exists and is open
        if self.compare_window is not None and self.compare_window.winfo_exists():
            # Bring existing window to front
            self.compare_window.lift()
            self.compare_window.focus_force()
            return
        
        self.compare_window = tk.Toplevel(self.root)
        self.compare_window.title("Compare Students")
        self.compare_window.geometry("500x400")
        
        # Handle window close event
        self.compare_window.protocol("WM_DELETE_WINDOW", self.close_compare_window)
        
        try:
            query = """
            SELECT TOP 10 s.FullName, AVG(e.MarksObtained) as Average
            FROM Students s
            JOIN ExamResults e ON s.StudentID = e.StudentID
            GROUP BY s.FullName
            ORDER BY Average DESC
            """
            
            df = pd.read_sql(query, self.db)
            
            if df.empty:
                tk.Label(self.compare_window, text="No data available").pack(pady=20)
                return
            
            # Simple listbox
            listbox = tk.Listbox(self.compare_window, font=("Arial", 11), height=15)
            listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            
            for i, (_, row) in enumerate(df.iterrows(), 1):
                listbox.insert(tk.END, f"{i}. {row['FullName']}: {row['Average']:.1f}%")
            
            # Add close button
            tk.Button(self.compare_window, text="Close", 
                     command=self.close_compare_window,
                     bg="#e74c3c", fg="white").pack(pady=10)
            
        except Exception as e:
            tk.Label(self.compare_window, text=f"Error: {str(e)}").pack(pady=20)
    
    def close_compare_window(self):
        """Close compare window properly"""
        if self.compare_window:
            self.compare_window.destroy()
            self.compare_window = None
    
    def show_statistics(self):
        """Show overall statistics - FIXED to prevent multiple windows"""
        # Check if stats window already exists and is open
        if self.stats_window is not None and self.stats_window.winfo_exists():
            # Bring existing window to front
            self.stats_window.lift()
            self.stats_window.focus_force()
            return
        
        self.stats_window = tk.Toplevel(self.root)
        self.stats_window.title("Statistics")
        self.stats_window.geometry("600x400")
        
        # Handle window close event
        self.stats_window.protocol("WM_DELETE_WINDOW", self.close_stats_window)
        
        try:
            cursor = self.db.cursor()
            
            # Get counts
            cursor.execute("SELECT COUNT(*) FROM Students")
            total_students = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT AVG(MarksObtained) FROM ExamResults")
            avg_score_result = cursor.fetchone()[0]
            avg_score = avg_score_result if avg_score_result is not None else 0
            
            stats_text = f"""DATABASE STATISTICS
{'='*40}

📊 Student Data:
• Total Students: {total_students}
• Average Score: {avg_score:.2f}%

📚 Subject Performance:"""

            # Get subject-wise averages
            cursor.execute("""
                SELECT s.SubjectName, AVG(e.MarksObtained) as AvgMarks
                FROM ExamResults e
                JOIN Subjects s ON e.SubjectID = s.SubjectID
                GROUP BY s.SubjectName
            """)
            
            subject_results = cursor.fetchall()
            if subject_results:
                for row in subject_results:
                    avg_marks = row[1] if row[1] is not None else 0
                    stats_text += f"\n• {row[0]}: {avg_marks:.2f}%"
            else:
                stats_text += "\n• No subject data available"
            
            stats_text += f"\n\n📈 Pass Rate:"
            
            # Calculate pass rate
            cursor.execute("""
                SELECT 
                    COUNT(CASE WHEN MarksObtained >= 50 THEN 1 END) * 100.0 / COUNT(*) 
                FROM ExamResults
            """)
            pass_rate_result = cursor.fetchone()[0]
            pass_rate = pass_rate_result if pass_rate_result is not None else 0
            stats_text += f"\n• Overall Pass Rate: {pass_rate:.2f}%"
            
            text_widget = scrolledtext.ScrolledText(self.stats_window, font=("Courier", 10))
            text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            text_widget.insert(1.0, stats_text)
            text_widget.config(state=tk.DISABLED)
            
            # Add close button
            tk.Button(self.stats_window, text="Close", 
                     command=self.close_stats_window,
                     bg="#e74c3c", fg="white").pack(pady=10)
            
        except Exception as e:
            tk.Label(self.stats_window, text=f"Error: {str(e)}").pack(pady=20)
    
    def close_stats_window(self):
        """Close statistics window properly"""
        if self.stats_window:
            self.stats_window.destroy()
            self.stats_window = None

# Run the application
if __name__ == "__main__":
    root = tk.Tk()
    app = ExamAnalyzerApp(root)
    root.mainloop()