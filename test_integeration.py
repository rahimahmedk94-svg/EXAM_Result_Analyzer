# test_integration.py
import pyodbc
from gemini_advisor import GeminiAdvisor

print("="*60)
print("TESTING GEMINI INTEGRATION")
print("="*60)

# Test 1: Check Gemini Advisor initialization
print("\n1. Testing GeminiAdvisor initialization...")
try:
    advisor = GeminiAdvisor()
    print(f"   ✅ GeminiAdvisor created")
    print(f"   ✅ AI Available: {advisor.ai_available}")
    if advisor.ai_available:
        print(f"   ✅ Selected model: {advisor.model_name}")
except Exception as e:
    print(f"   ❌ Error: {e}")

# Test 2: Check database connection
print("\n2. Testing database connection...")
try:
    conn = pyodbc.connect(
        r"Driver={SQL Server};"
        r"Server=DESKTOP-LAOGRBF\SQLEXPRESS;"
        r"Database=StudentExamDB;"
        r"Trusted_Connection=yes;"
    )
    print("   ✅ Database connected")
    
    # Test 3: Check if students exist
    print("\n3. Checking database data...")
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM Students")
    student_count = cursor.fetchone()[0]
    print(f"   ✅ Found {student_count} students")
    
    if student_count > 0:
        # Test 4: Try analyzing first student
        print("\n4. Testing student analysis...")
        cursor.execute("SELECT TOP 1 StudentID FROM Students")
        first_student_id = cursor.fetchone()[0]
        
        print(f"   Analyzing Student ID: {first_student_id}")
        result = advisor.analyze_student(first_student_id, conn)
        
        if result.get('status') == 'success':
            print("   ✅ Analysis successful!")
            print(f"   ✅ Student: {result['student_name']}")
            print(f"   ✅ Average: {result['average_score']:.2f}%")
            print(f"   ✅ Performance: {result['performance_category']}")
            print(f"   ✅ AI Advice: {result['ai_advice'][:100]}...")
            # Test saving analysis to DB (verifies column-size handling)
            try:
                saved = advisor.save_analysis(first_student_id, result, conn)
                print(f"   ✅ Save analysis returned: {saved}")
            except Exception as e:
                print(f"   ❌ Save analysis error: {e}")
        else:
            print(f"   ❌ Analysis failed: {result.get('error')}")
    else:
        print("   ⚠️  No students in database. Run data_loader.py first.")
    
    conn.close()
    
except Exception as e:
    print(f"   ❌ Database error: {e}")

print("\n" + "="*60)
print("TEST COMPLETE")
print("="*60)