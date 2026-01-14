from gemini_advisor import GeminiAdvisor
import pyodbc
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError

advisor = GeminiAdvisor()
conn = pyodbc.connect(
    r"Driver={SQL Server};"
    r"Server=DESKTOP-LAOGRBF\SQLEXPRESS;"
    r"Database=StudentExamDB;"
    r"Trusted_Connection=yes;"
)
print('Starting analysis (timeout 20s)...')

with ThreadPoolExecutor(max_workers=1) as ex:
    fut = ex.submit(advisor.analyze_student, 1, conn)
    try:
        result = fut.result(timeout=20)
        print('Result status:', result.get('status'))
        print('AI source:', result.get('ai_source'))
        print('Advice preview:', result.get('ai_advice')[:200])
    except TimeoutError:
        print('Analysis timed out (20s)')
    except Exception as e:
        print('Analysis raised:', e)

conn.close()