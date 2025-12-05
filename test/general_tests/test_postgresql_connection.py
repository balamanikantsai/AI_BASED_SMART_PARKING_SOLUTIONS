"""
Test PostgreSQL Connection
Tests the connection to parking_db with parking_manager user
"""
import psycopg

print("Testing PostgreSQL Connection...")
print("-" * 50)

try:
    # Connection parameters
    conn_params = {
        'host': 'localhost',
        'port': 5432,
        'dbname': 'parking_db',
        'user': 'parking_manager',
        'password': 'Parking@7812'
    }
    
    print(f"Connecting to: {conn_params['dbname']}")
    print(f"User: {conn_params['user']}")
    print(f"Host: {conn_params['host']}:{conn_params['port']}")
    print()
    
    # Attempt connection
    conn = psycopg.connect(**conn_params)
    
    print("✅ PostgreSQL Connected Successfully!")
    print()
    print("Connection Info:")
    print(f"  Database: {conn.info.dbname}")
    print(f"  User: {conn.info.user}")
    print(f"  Host: {conn.info.host}")
    print(f"  Port: {conn.info.port}")
    print()
    
    # Test query
    print("Running test query...")
    cursor = conn.execute("SELECT version()")
    version = cursor.fetchone()[0]
    print(f"✅ PostgreSQL Version: {version.split(',')[0]}")
    
    # Check current database
    cursor = conn.execute("SELECT current_database(), current_user")
    db, user = cursor.fetchone()
    print(f"✅ Current Database: {db}")
    print(f"✅ Current User: {user}")
    
    # List tables
    print()
    print("Checking tables in database...")
    cursor = conn.execute("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public'
    """)
    tables = cursor.fetchall()
    
    if tables:
        print(f"✅ Found {len(tables)} table(s):")
        for table in tables:
            print(f"   - {table[0]}")
    else:
        print("ℹ️  No tables found (database is empty)")
    
    conn.close()
    print()
    print("-" * 50)
    print("✅ All connection tests passed!")
    
except psycopg.OperationalError as e:
    print(f"❌ Connection failed: {e}")
    print()
    print("Troubleshooting:")
    print("  1. Check if PostgreSQL service is running")
    print("  2. Verify username and password are correct")
    print("  3. Ensure database 'parking_db' exists")
    print("  4. Check if user 'parking_manager' has permissions")
    
except Exception as e:
    print(f"❌ Unexpected error: {e}")
