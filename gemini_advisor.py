# gemini_advisor.py
import warnings
warnings.filterwarnings("ignore")

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
import os
from dotenv import load_dotenv
import pandas as pd

load_dotenv()

class GeminiAdvisor:
    def __init__(self, api_key=None):
        # Configure Gemini
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        # Allow configuring the model via env var, default to text-bison (widely supported)
        self.model_name = os.getenv('GEMINI_MODEL', 'models/text-bison-001')

        if self.api_key and self.api_key != 'your_gemini_api_key_here' and GEMINI_AVAILABLE:
            try:
                genai.configure(api_key=self.api_key)
                # Don't assume a specific client object exists across versions; defer to call-time
                self.model = None

                # Try to discover available models for better compatibility
                try:
                    models_resp = genai.list_models()
                    models_list = []
                    if isinstance(models_resp, dict):
                        models_list = models_resp.get('models') or models_resp.get('modelSummaries') or []
                    else:
                        models_list = models_resp

                    names = []
                    for m in models_list:
                        if isinstance(m, dict):
                            name = m.get('name') or m.get('model')
                        else:
                            name = getattr(m, 'name', None)
                        if name:
                            names.append(name)

                    self.available_models = names
                    # Prefer bison/gemini/text models
                    preferred = None
                    for candidate in names:
                        low = candidate.lower()
                        if 'bison' in low or 'gemini' in low or 'text' in low:
                            preferred = candidate
                            break
                    if preferred:
                        self.model_name = preferred
                    elif names:
                        self.model_name = names[0]

                    print(f"Discovered {len(names)} models; selected: {self.model_name}")
                except Exception as e:
                    # Listing models failed — that's OK, we'll try with configured model_name and handle failures later
                    print(f"Could not list models: {e}")

                self.ai_available = True
                self.last_ai_source = 'unknown'
                print(f"Gemini AI configured (model={self.model_name})")
            except Exception as e:
                self.ai_available = False
                self.last_ai_source = 'local'
                print(f"Gemini configure failed: {e}. Falling back to local AI.")
        else:
            self.ai_available = False
            self.last_ai_source = 'local'
            print("Using local AI (no Gemini key or library)")
    
    def analyze_student(self, student_id, db_connection):
        """Analyze student performance using Gemini AI - RENAMED METHOD"""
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
            if self.ai_available:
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
                'ai_source': getattr(self, 'last_ai_source', 'local'),
                'performance_category': self.get_performance_category(average_score),
                'risk_level': self.get_risk_level(average_score),
                'status': 'success'
            }
            
        except Exception as e:
            print(f"Error in analyze_student: {str(e)}")
            return {"error": f"Analysis failed: {str(e)}", "status": "error"}
    
    def get_gemini_advice(self, student_data, average_score, weak_subjects):
        """Get advice from Gemini AI (tries multiple client calls for compatibility and will re-discover models if needed)."""
        prompt = self.create_prompt(student_data, average_score, weak_subjects)
        errors = []

        import subprocess, json, sys
        import os

        def _try_with_model(model_name):
            local_errors = []
            # prefer order and use method-specific timeouts
            methods = [('generate_text', 8), ('TextGenerationModel', 10), ('GenerativeModel', 12)]

            # ensure unsupported cache exists
            self.model_unsupported_methods = getattr(self, 'model_unsupported_methods', {})
            if model_name not in self.model_unsupported_methods:
                self.model_unsupported_methods[model_name] = set()

            for method, to in methods:
                # Skip if cached unsupported
                if method in self.model_unsupported_methods.get(model_name, set()):
                    msg = f"Skipping {method} for {model_name} (cached unsupported)"
                    print(msg)
                    local_errors.append(msg)
                    continue

                # If model metadata indicates unsupported capability, skip early
                try:
                    supported = None
                    if hasattr(self, 'model_info') and self.model_info:
                        info = self.model_info.get(model_name)
                        if info and isinstance(info, dict):
                            # common keys: 'supportedMethods', 'capabilities', 'methods'
                            if 'supportedMethods' in info:
                                supported = info['supportedMethods']
                            elif 'capabilities' in info:
                                supported = info['capabilities']
                            elif 'methods' in info:
                                supported = info['methods']
                    if supported is not None:
                        # simple check: method name substr in any supported entry
                        if not any(method.split(' ')[0].lower() in str(s).lower() for s in (supported or [])):
                            msg = f"Skipping {method} for {model_name} (not in model metadata)"
                            local_errors.append(msg)
                            print(msg)
                            # Cache unsupported for this model
                            self.model_unsupported_methods[model_name].add(method)
                            continue
                except Exception as e:
                    # If metadata parsing fails, just proceed
                    print(f"Model metadata parse error: {e}")

                try:
                    print(f"Running helper for method={method} model={model_name} (timeout={to}s)")
                    runner = os.path.join(os.path.dirname(__file__), 'gemini_child_runner.py')
                    env = os.environ.copy()
                    # Ensure child has API key under common env names
                    if getattr(self, 'api_key', None):
                        env['GEMINI_API_KEY'] = self.api_key
                        env['GOOGLE_API_KEY'] = self.api_key
                    proc = subprocess.run([sys.executable, runner, method, model_name], input=prompt, text=True, capture_output=True, timeout=to, env=env)
                    out = proc.stdout.strip()
                    if not out:
                        msg = f'{method} returned empty output, stderr: {proc.stderr.strip()}'
                        local_errors.append(msg)
                        # Cache as unsupported if stderr indicates not available, unsupported, or stuck
                        stderr_lower = proc.stderr.lower()
                        if any(k in stderr_lower for k in ['not available', 'not supported', 'keyboardinterrupt', 'timeout', 'deadline', 'connection refused', 'unavailable']):
                            print(f"Caching unsupported method {method} for model {model_name} due to stderr: {proc.stderr.strip()[:200]}")
                            self.model_unsupported_methods[model_name].add(method)
                        continue
                    try:
                        obj = json.loads(out)
                    except Exception as e:
                        local_errors.append(f'{method} invalid json output: {e}: {out[:200]}')
                        continue
                    if obj.get('text'):
                        print(f"{method} produced text (len={len(obj['text'])})")
                        return obj['text'], None
                    else:
                        err = obj.get('error')
                        dbg = obj.get('debug')
                        local_errors.append(f"{method} error: {err}; debug={dbg[:200] if dbg else 'None'}")
                        # If error indicates not available or method not supported, cache it
                        if err and ('not available' in err.lower() or 'not supported' in err.lower() or 'no generation method' in err.lower()):
                            print(f"Caching unsupported method {method} for model {model_name} due to error: {err}")
                            self.model_unsupported_methods[model_name].add(method)
                except subprocess.TimeoutExpired:
                    local_errors.append(f'{method} timed out')
                    print(f"Method {method} timed out for model {model_name}; caching as unsupported")
                    self.model_unsupported_methods[model_name].add(method)
                except Exception as ex:
                    local_errors.append(f'{method} runner error: {ex}')
            return None, local_errors

        # First attempt with the selected model_name
        if GEMINI_AVAILABLE:
            text, local_errs = _try_with_model(self.model_name)
            if text:
                self.last_ai_source = 'gemini'
                return text
            errors.extend(local_errs or [])

            # If we see model-not-found or similar, try listing models and pick a supported one
            retry_needed = any('not found' in (e or '').lower() or '404' in (e or '') or 'is not supported' in (e or '').lower() for e in errors)
            if retry_needed:
                try:
                    models_resp = genai.list_models()
                    names = []
                    model_map = {}
                    if isinstance(models_resp, dict):
                        models = models_resp.get('models') or models_resp.get('modelSummaries') or []
                    else:
                        models = models_resp
                    for m in models:
                        if isinstance(m, dict):
                            name = m.get('name') or m.get('model')
                            model_map[name] = m
                        else:
                            name = getattr(m, 'name', None)
                            model_map[name] = m
                        if name:
                            names.append(name)

                    # store available model metadata
                    self.available_models = names
                    self.model_info = model_map

                    print('ListModels returned (sample):', names[:10])
                    # pick candidate based on name
                    for candidate in names:
                        low = candidate.lower()
                        if 'bison' in low or 'gemini' in low or 'text' in low:
                            new_model = candidate
                            break
                    else:
                        new_model = names[0] if names else None

                    if new_model and new_model != self.model_name:
                        print(f"Retrying with discovered model: {new_model}")
                        self.model_name = new_model
                        text, local_errs = _try_with_model(self.model_name)
                        if text:
                            self.last_ai_source = 'gemini'
                            return text
                        errors.extend(local_errs or [])
                except Exception as e:
                    errors.append(f'ListModels error: {e}')

        # If all Gemini attempts failed, print errors and fall back
        print('Gemini attempts failed:', errors)
        self.last_ai_source = 'local'
        return self.get_local_advice(average_score, weak_subjects)
    
    def create_prompt(self, student_data, average_score, weak_subjects):
        """Create prompt for Gemini AI"""
        prompt = f"""
        You are an expert education advisor. Analyze this student's performance:

        STUDENT PROFILE:
        - Name: {student_data['name']}
        - Gender: {student_data['gender']}
        - Parent Education: {student_data['parent_education']}
        - Test Preparation: {student_data['test_prep']}

        PERFORMANCE:
        - Average Score: {average_score:.1f}%
        - Total Subjects: {len(student_data['subjects'])}
        
        SUBJECT-WISE PERFORMANCE:
        """
        
        for subject in student_data['subjects']:
            prompt += f"- {subject['subject']}: {subject['marks']} marks (Grade: {subject['grade']})\n"
        
        prompt += f"""
        WEAK SUBJECTS (Below 60%): {', '.join(weak_subjects) if weak_subjects else 'None'}

        Provide:
        1. Overall assessment (2-3 sentences)
        2. 3 specific improvement suggestions
        3. Study plan for next 30 days
        4. Recommended learning resources
        5. Motivational message

        Keep it practical and encouraging.
        """
        
        return prompt
    
    def get_local_advice(self, average_score, weak_subjects):
        """Generate advice locally"""
        if average_score < 40:
            advice = f"""
            URGENT ACTION REQUIRED

            Overall Performance: {average_score:.1f}%
            Status: Critical - High Risk of Failure
            
            IMMEDIATE ACTIONS:
            1. Study minimum 3 hours daily
            2. Focus on basic concepts only
            3. Seek daily help from teachers
            4. Involve parents in monitoring
            
            PRIORITY SUBJECTS: {', '.join(weak_subjects) if weak_subjects else 'All subjects'}
            
            You need consistent effort to improve. Start today!
            """
        elif average_score < 60:
            advice = f"""
            NEEDS IMPROVEMENT

            Overall Performance: {average_score:.1f}%
            Status: Below Average - Needs Attention
            
            ACTION PLAN:
            1. Study 2 hours daily consistently
            2. Focus on weak subjects first
            3. Practice past papers weekly
            4. Join a study group
            
            FOCUS AREAS: {', '.join(weak_subjects) if weak_subjects else 'All subjects equally'}
            
            Consistent effort will bring positive results.
            """
        elif average_score < 80:
            advice = f"""
            GOOD PERFORMANCE

            Overall Performance: {average_score:.1f}%
            Status: Good - Keep Improving
            
            NEXT GOALS:
            1. Aim for 80%+ average
            2. Help classmates who are struggling
            3. Participate in academic competitions
            4. Explore advanced topics
            
            You are doing well. Maintain consistency!
            """
        else:
            advice = f"""
            EXCELLENT PERFORMANCE

            Overall Performance: {average_score:.1f}%
            Status: Excellent - Outstanding Work
            
            EXCELLENCE PLAN:
            1. Become a peer tutor for others
            2. Work on research projects
            3. Prepare for national competitions
            4. Take on leadership roles
            
            Your future looks bright. Continue aiming higher!
            """
        
        return advice
    
    def get_performance_category(self, average_score):
        """Categorize performance"""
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
        """Determine risk level"""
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
                print("AI_Analysis table does not exist. Creating...")
                # Create with sufficiently large columns for text
                create_table = """
                CREATE TABLE AI_Analysis (
                    AnalysisID INT IDENTITY(1,1) PRIMARY KEY,
                    StudentID INT,
                    AnalysisDate DATETIME DEFAULT GETDATE(),
                    AverageScore DECIMAL(5,2),
                    OverallGrade NVARCHAR(200),
                    WeakSubjects NVARCHAR(500),
                    AI_Advice NVARCHAR(MAX),
                    ImprovementTips NVARCHAR(MAX),
                    FOREIGN KEY (StudentID) REFERENCES Students(StudentID)
                )
                """
                cursor.execute(create_table)
                db_connection.commit()
                print("AI_Analysis table created successfully.")
            else:
                # Ensure OverallGrade column is large enough for the value we will insert
                try:
                    cursor.execute("SELECT CHARACTER_MAXIMUM_LENGTH FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME='AI_Analysis' AND COLUMN_NAME='OverallGrade'")
                    col_info = cursor.fetchone()
                    if col_info and col_info[0] is not None:
                        maxlen = col_info[0]
                        needed = max(20, len(analysis['performance_category']))
                        if maxlen < needed:
                            print(f"Altering OverallGrade from {maxlen} to {max(200, needed)}")
                            cursor.execute(f"ALTER TABLE AI_Analysis ALTER COLUMN OverallGrade NVARCHAR(200)")
                            db_connection.commit()
                except Exception as e:
                    print(f"Could not verify/alter OverallGrade column: {e}")
            
            # Insert analysis
            insert_query = """
            INSERT INTO AI_Analysis 
            (StudentID, AverageScore, OverallGrade, WeakSubjects, AI_Advice, ImprovementTips)
            VALUES (?, ?, ?, ?, ?, ?)
            """
            
            weak_subjects_str = ', '.join(analysis['weak_subjects']) if analysis['weak_subjects'] else 'None'
            improvement_tips = "Focus on weak areas, practice regularly, seek help when needed."
            
            cursor.execute(insert_query, (
                student_id,
                analysis['average_score'],
                analysis['performance_category'],
                weak_subjects_str,
                analysis['ai_advice'],
                improvement_tips
            ))
            
            db_connection.commit()
            print(f"Analysis saved for student ID: {student_id}")
            return True
            
        except Exception as e:
            print(f"Error saving analysis: {str(e)}")
            return False
    
    def generate_study_plan(self, weak_subjects, available_hours=2):
        """Generate study plan"""
        if not weak_subjects:
            return "No weak subjects identified. Maintain current study routine."
        
        plan = f"""
        4-WEEK STUDY PLAN FOR WEAK SUBJECTS
        
        Weak Subjects: {', '.join(weak_subjects)}
        Daily Study Time: {available_hours} hours
        Target: Improve by 20% in next assessment
        
        WEEK 1: Foundation Building
        - Focus on basic concepts of each weak subject
        - Complete textbook exercises
        - Daily practice: 30 minutes per subject
        
        WEEK 2: Practice & Application
        - Solve practice problems
        - Work on past papers
        - Identify specific problem areas
        
        WEEK 3: Revision & Testing
        - Revise all topics
        - Take weekly mock tests
        - Analyze mistakes
        
        WEEK 4: Final Preparation
        - Focus on weak areas
        - Final revision
        - Practice under exam conditions
        
        DAILY SCHEDULE:
        - Morning (1 hour): Theory and concepts
        - Evening (1 hour): Practice problems
        - Night (30 min): Revision and planning
        
        TIPS:
        1. Take short breaks every 45 minutes
        2. Maintain a study journal
        3. Seek help when stuck
        4. Regular self-assessment
        """
        
        return plan