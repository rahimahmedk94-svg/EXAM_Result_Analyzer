# gemini_advisor.py - UPDATED WITH NEW google-genai SDK (Fixed for Windows)
import os
import warnings
import pandas as pd
import traceback

warnings.filterwarnings("ignore")

try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

from dotenv import load_dotenv

load_dotenv()


class GeminiAdvisor:
    def __init__(self, api_key=None):
        """Initialize Gemini Advisor with new google-genai SDK"""
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        self.model_name = os.getenv('GEMINI_MODEL', 'models/gemini-2.5-flash')
        self.client = None
        self.ai_available = False
        self.last_ai_source = 'local'

        if self.api_key and self.api_key != 'your_gemini_api_key_here' and GEMINI_AVAILABLE:
            try:
                self.client = genai.Client(api_key=self.api_key)
                self.ai_available = True
                self.last_ai_source = 'gemini'
                print(f"[OK] Gemini AI initialized with model: {self.model_name}")
            except Exception as e:
                self.ai_available = False
                self.last_ai_source = 'local'
                print(f"[ERROR] Error initializing Gemini: {e}")
        else:
            print("[WARNING] Using local AI (no Gemini API key or library installed)")

    def analyze_student(self, student_id, db_connection):
        """Analyze student performance"""
        try:
            # Fetch student data
            student_query = f"""
            SELECT s.FullName, s.Gender, s.Ethnicity, s.ParentEducation, 
                   s.LunchType, s.TestPrep,
                   sub.SubjectName, e.MarksObtained, e.Grade
            FROM Students s
            JOIN ExamResults e ON s.StudentID = e.StudentID
            JOIN Subjects sub ON e.SubjectID = sub.SubjectID
            WHERE s.StudentID = {student_id}
            """
            
            df = pd.read_sql(student_query, db_connection)
            
            if df.empty:
                return {"error": "Student data not found.", "status": "error"}
            
            # Calculate statistics
            total_marks = df['MarksObtained'].sum()
            total_subjects = len(df)
            average_score = total_marks / total_subjects if total_subjects > 0 else 0
            
            # Identify weak/strong subjects
            weak_subjects = df[df['MarksObtained'] < 60]['SubjectName'].tolist()
            strong_subjects = df[df['MarksObtained'] >= 80]['SubjectName'].tolist()
            
            # Get AI advice
            if self.ai_available and self.client:
                # Prepare data for AI
                analysis_data = {
                    'name': df.iloc[0]['FullName'],
                    'gender': df.iloc[0]['Gender'],
                    'ethnicity': df.iloc[0]['Ethnicity'],
                    'parent_education': df.iloc[0]['ParentEducation'],
                    'test_prep': df.iloc[0]['TestPrep'],
                    'subjects': []
                }
                
                for _, row in df.iterrows():
                    analysis_data['subjects'].append({
                        'subject': row['SubjectName'],
                        'marks': row['MarksObtained'],
                        'grade': row['Grade']
                    })
                
                advice = self.get_gemini_advice(analysis_data, average_score, weak_subjects)
            else:
                self.last_ai_source = 'local'
                advice = self.get_local_advice(average_score, weak_subjects)
            
            return {
                'student_name': df.iloc[0]['FullName'],
                'average_score': average_score,
                'weak_subjects': weak_subjects,
                'strong_subjects': strong_subjects,
                'total_subjects': total_subjects,
                'ai_advice': advice,
                'ai_source': self.last_ai_source,
                'performance_category': self.get_performance_category(average_score),
                'risk_level': self.get_risk_level(average_score),
                'status': 'success'
            }
            
        except Exception as e:
            print(f"[ERROR] Error in analyze_student: {str(e)}")
            return {"error": f"Analysis failed: {str(e)}", "status": "error"}

    def get_gemini_advice(self, student_data, average_score, weak_subjects):
        """Get advice from Gemini AI using the new SDK"""
        try:
            prompt = self.create_prompt(student_data, average_score, weak_subjects)
            
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            advice = response.text
            self.last_ai_source = 'gemini'
            print("[OK] Gemini advice generated successfully")
            return advice
            
        except Exception as e:
            print(f"[ERROR] Gemini API failed: {e}")
            self.last_ai_source = 'local'
            return self.get_local_advice(average_score, weak_subjects)

    def create_prompt(self, student_data, average_score, weak_subjects):
        """Create prompt for Gemini AI"""
        prompt = f"""
You are an expert education advisor. Analyze this student's performance and provide personalized recommendations.

STUDENT PROFILE:
- Name: {student_data['name']}
- Gender: {student_data['gender']}
- Parent Education Level: {student_data['parent_education']}
- Test Preparation: {student_data['test_prep']}

PERFORMANCE METRICS:
- Average Score: {average_score:.1f}%
- Total Subjects: {len(student_data['subjects'])}

SUBJECT-WISE PERFORMANCE:
"""
        
        for subject in student_data['subjects']:
            prompt += f"- {subject['subject']}: {subject['marks']} marks (Grade: {subject['grade']})\n"
        
        prompt += f"""
WEAK SUBJECTS (Below 60%): {', '.join(weak_subjects) if weak_subjects else 'None'}

Please provide:
1. Overall Assessment (2-3 sentences about their current performance)
2. 3 Specific Improvement Suggestions (actionable steps)
3. Study Plan for Next 30 Days (week-by-week breakdown)
4. Recommended Learning Resources (books, platforms, tutoring)
5. Motivational Message (encouraging words)

Keep the advice practical, encouraging, and specific to their situation.
"""
        
        return prompt

    def get_local_advice(self, average_score, weak_subjects):
        """Generate advice locally (fallback)"""
        if average_score < 40:
            advice = f"""
[URGENT ACTION REQUIRED]

Overall Performance: {average_score:.1f}%
Status: CRITICAL - High Risk of Failure

IMMEDIATE ACTIONS:
1. Study minimum 3 hours daily with focus
2. Start with basic concepts and fundamentals
3. Seek daily help from teachers/tutors
4. Involve parents in tracking your progress
5. Join peer study groups for support

PRIORITY SUBJECTS: {', '.join(weak_subjects) if weak_subjects else 'All subjects'}

[CRITICAL] Your current performance is concerning. You need consistent, focused effort starting TODAY to improve.
Speak with your teachers, parents, and counselors. Help is available!

Remember: It's never too late to turn things around with dedication!
"""
        elif average_score < 60:
            advice = f"""
[NEEDS IMPROVEMENT]

Overall Performance: {average_score:.1f}%
Status: Below Average - Requires Attention

YOUR ACTION PLAN:
1. Study 2 hours daily with consistent schedule
2. Focus on weak subjects first, then strengthen others
3. Practice past papers and sample questions weekly
4. Join or form a study group with classmates
5. Get regular feedback from your teachers

FOCUS AREAS: {', '.join(weak_subjects) if weak_subjects else 'All subjects equally'}

[KEY INSIGHT] You have the potential to do better. With consistent effort over the next
few weeks, you can improve significantly. Don't give up!

Next Steps:
- Create a study timetable
- Identify your learning style (visual, auditory, kinesthetic)
- Schedule regular revision sessions
"""
        elif average_score < 80:
            advice = f"""
[GOOD PERFORMANCE - Keep Improving!]

Overall Performance: {average_score:.1f}%
Status: Good - Moving in the Right Direction

YOUR NEXT GOALS:
1. Target 80%+ average in next assessment
2. Help struggling classmates (teaching reinforces learning)
3. Participate in academic competitions/olympiads
4. Explore advanced topics beyond curriculum
5. Develop research and presentation skills

AREAS TO STRENGTHEN: Any subjects below 75%

[OPPORTUNITY] You're doing well! Now is the time to push towards excellence.
Challenge yourself with harder problems and deeper understanding.

Growth Opportunities:
- Take on leadership in study groups
- Explore subject-related projects
- Prepare for competitive exams
- Develop expertise in your strong areas
"""
        else:
            advice = f"""
[EXCELLENT PERFORMANCE - Outstanding Achievement!]

Overall Performance: {average_score:.1f}%
Status: EXCELLENT - Outstanding Work

YOUR EXCELLENCE PLAN:
1. Become a peer tutor/mentor for struggling students
2. Work on independent research or projects
3. Prepare for national/state competitions
4. Take on academic leadership roles
5. Explore interdisciplinary connections

[CONGRATULATIONS] Your dedication shows! You're excelling and setting an example for others.

Your Next Chapter:
- Consider advanced courses or certifications
- Develop critical thinking and problem-solving
- Share your knowledge with others
- Explore career paths in areas of strength
- Aim for even higher goals in competitive exams

Keep this momentum going! Your hard work will open doors to excellent opportunities!
"""
        
        return advice

    def get_performance_category(self, average_score):
        """Categorize performance level"""
        if average_score >= 85:
            return "Outstanding"
        elif average_score >= 75:
            return "Excellent"
        elif average_score >= 60:
            return "Good"
        elif average_score >= 50:
            return "Average"
        elif average_score >= 40:
            return "Below Average"
        else:
            return "Critical"

    def get_risk_level(self, average_score):
        """Determine academic risk level"""
        if average_score < 40:
            return "Critical Risk"
        elif average_score < 60:
            return "High Risk"
        elif average_score < 75:
            return "Medium Risk"
        else:
            return "Low Risk"

    def save_analysis(self, student_id, analysis, db_connection):
        """Save analysis to database"""
        try:
            cursor = db_connection.cursor()
            
            # Check if table exists
            table_check = """
            IF EXISTS (SELECT * FROM sysobjects WHERE name='AI_Analysis' AND xtype='U')
            SELECT 1 ELSE SELECT 0
            """
            
            cursor.execute(table_check)
            table_exists = cursor.fetchone()[0]
            
            if not table_exists:
                # Create table
                create_table = """
                CREATE TABLE AI_Analysis (
                    AnalysisID INT PRIMARY KEY IDENTITY(1,1),
                    StudentID INT NOT NULL,
                    AverageScore FLOAT,
                    OverallGrade VARCHAR(50),
                    WeakSubjects VARCHAR(500),
                    AI_Advice VARCHAR(MAX),
                    ImprovementTips VARCHAR(MAX),
                    CreatedDate DATETIME DEFAULT GETDATE(),
                    FOREIGN KEY (StudentID) REFERENCES Students(StudentID)
                )
                """
                cursor.execute(create_table)
                db_connection.commit()
            
            # Insert analysis
            insert_query = """
            INSERT INTO AI_Analysis 
            (StudentID, AverageScore, OverallGrade, WeakSubjects, AI_Advice, ImprovementTips)
            VALUES (?, ?, ?, ?, ?, ?)
            """
            
            weak_subjects_str = ', '.join(analysis['weak_subjects']) if analysis['weak_subjects'] else 'None'
            improvement_tips = "Focus on weak areas, practice regularly, seek help when needed, stay consistent."
            
            cursor.execute(insert_query, (
                student_id,
                analysis['average_score'],
                analysis['performance_category'],
                weak_subjects_str,
                analysis['ai_advice'][:3000],  # Limit to 3000 chars for VARCHAR(MAX)
                improvement_tips
            ))
            
            db_connection.commit()
            print(f"[OK] Analysis saved for student ID: {student_id}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Error saving analysis: {str(e)}")
            return False

    def generate_study_plan(self, weak_subjects, available_hours=2):
        """Generate a 4-week study plan"""
        if not weak_subjects:
            return "No weak subjects identified. Maintain your current study routine and aim for excellence!"
        
        plan = f"""
[4-WEEK STUDY PLAN FOR IMPROVEMENT]

Weak Subjects: {', '.join(weak_subjects)}
Daily Study Time: {available_hours} hours
Target: Improve by 15-20% in next assessment

======================================

WEEK 1: FOUNDATION BUILDING
- Focus on basic concepts and fundamentals
- Complete textbook exercises for each subject
- Daily practice: {available_hours//len(weak_subjects) if weak_subjects else 1} minutes per subject
- Create concept maps and notes

WEEK 2: PRACTICE & APPLICATION
- Solve practice problems and worksheets
- Work through previous year papers
- Identify specific problem areas
- Practice with increasing difficulty

WEEK 3: REVISION & TESTING
- Revise all topics covered
- Take weekly mock tests
- Analyze mistakes and learn from them
- Focus on weaker sub-topics

WEEK 4: FINAL PREPARATION
- Focus on weakest areas
- Final comprehensive revision
- Practice under exam conditions
- Build confidence

======================================

DAILY SCHEDULE:
Morning (1 hour):     Theory, concepts, and explanations
Evening (1 hour):     Practice problems and application
Night (30 min):       Revision and planning for next day

TIPS FOR SUCCESS:
* Take 5-minute breaks every 45 minutes
* Maintain a study journal/progress tracker
* Ask for help when stuck (don't skip)
* Self-assess every 3-4 days
* Stay hydrated and get adequate sleep
* Use active recall and spaced repetition
* Study in a quiet, distraction-free environment
"""
        
        return plan
