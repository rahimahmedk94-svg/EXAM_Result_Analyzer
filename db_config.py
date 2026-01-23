# db_config.py - Database Configuration Helper
import os
from dotenv import load_dotenv

load_dotenv()


class DatabaseConfig:
    """Centralized database configuration"""
    
    @staticmethod
    def get_connection_string(use_windows_auth=False):
        """Build connection string from environment variables"""
        server = os.getenv('DB_SERVER', 'localhost')
        database = os.getenv('DB_NAME', 'StudentExamDB')
        username = os.getenv('DB_USER', 'sa')
        password = os.getenv('DB_PASSWORD', '')
        
        if use_windows_auth:
            # Windows Authentication
            conn_str = f'DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes'
        else:
            # SQL Server Authentication
            if username and password:
                conn_str = f'DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};UID={username};PWD={password}'
            else:
                conn_str = f'DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes'
        
        return conn_str
    
    @staticmethod
    def validate_connection():
        """Validate database configuration"""
        try:
            import pyodbc
            conn_str = DatabaseConfig.get_connection_string()
            connection = pyodbc.connect(conn_str)
            connection.close()
            print("[OK] Database connection validated successfully")
            return True
        except ImportError:
            print("[ERROR] pyodbc not installed. Run: pip install pyodbc")
            return False
        except Exception as e:
            print(f"[ERROR] Database connection validation failed: {str(e)}")
            print("\nTroubleshooting steps:")
            print("1. Verify SQL Server is running")
            print("2. Check server name: " + os.getenv('DB_SERVER', 'localhost'))
            print("3. Check database name: " + os.getenv('DB_NAME', 'StudentExamDB'))
            print("4. Verify credentials in .env file")
            print("5. Install ODBC Driver 17: https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server")
            return False
    
    @staticmethod
    def print_config():
        """Print current database configuration (without password)"""
        print("=" * 50)
        print("DATABASE CONFIGURATION")
        print("=" * 50)
        print(f"Server: {os.getenv('DB_SERVER', 'localhost')}")
        print(f"Database: {os.getenv('DB_NAME', 'StudentExamDB')}")
        print(f"User: {os.getenv('DB_USER', 'sa')}")
        print(f"Password: {'***' if os.getenv('DB_PASSWORD') else '(using Windows Auth)'}")
        print("=" * 50)


if __name__ == "__main__":
    print("Testing database configuration...\n")
    DatabaseConfig.print_config()
    print()
    DatabaseConfig.validate_connection()
