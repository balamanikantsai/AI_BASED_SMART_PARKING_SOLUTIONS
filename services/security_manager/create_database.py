import sqlite3
import os

# ================================
# CONFIGURATION
# ================================
DATABASE_NAME = "parking_system.db"
SCHEMA_FILE = "database_schema_sqlite.sql"
OUTPUT_DIR = "."  # Create in the current directory

# ================================
# MAIN EXECUTION
# ================================
def create_database():
    """
    Creates an SQLite database from a given SQL schema file.
    """
    db_path = os.path.join(OUTPUT_DIR, DATABASE_NAME)
    
    # Check if schema file exists
    if not os.path.exists(SCHEMA_FILE):
        print(f"[ERROR] Schema file not found: {SCHEMA_FILE}")
        return

    # Check if database already exists
    if os.path.exists(db_path):
        print(f"[INFO] Database '{db_path}' already exists. Skipping creation.")
        return

    print(f"========================================================")
    print(f"CREATING SQLITE DATABASE")
    print(f"========================================================")
    print(f"  - Database file: {db_path}")
    print(f"  - Schema source: {SCHEMA_FILE}")

    try:
        # Connect to the database (this will create the file)
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        print(f"\n[STEP 1] Successfully created and connected to '{db_path}'")

        # Read the SQL schema file
        with open(SCHEMA_FILE, 'r') as f:
            sql_script = f.read()
        print(f"[STEP 2] Successfully read schema from '{SCHEMA_FILE}'")

        # Execute the SQL script to create tables
        cursor.executescript(sql_script)
        print("[STEP 3] Executing SQL script to create tables...")

        # Verify that tables were created
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        print("\n[STEP 4] Verifying table creation...")
        if tables:
            print("  - Success! The following tables were created:")
            for table in tables:
                print(f"    - {table[0]}")
        else:
            print("[ERROR] No tables were created. Please check the schema file.")

        # Commit changes and close the connection
        conn.commit()
        conn.close()
        
        print(f"\n========================================================")
        print(f"DATABASE CREATION COMPLETE")
        print(f"========================================================")

    except sqlite3.Error as e:
        print(f"\n[DATABASE ERROR] An error occurred: {e}")
        # Clean up by deleting the potentially corrupt DB file
        if os.path.exists(db_path):
            os.remove(db_path)
            print(f"  - Cleaned up partially created database file.")

if __name__ == "__main__":
    create_database()
