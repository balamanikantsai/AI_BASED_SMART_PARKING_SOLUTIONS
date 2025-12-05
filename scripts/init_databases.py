"""
Database Initialization Script
==============================

This script initializes both PostgreSQL and MongoDB databases for the parking system.

Features:
- Creates all PostgreSQL tables with proper constraints and indexes
- Creates MongoDB collections with indexes
- Validates schema after creation
- Reports detailed status for each operation

Usage:
    python scripts/init_databases.py
"""

import sys
import os
from pathlib import Path
from datetime import datetime

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "services"))

# Load environment variables
try:
    from dotenv import load_dotenv
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        load_dotenv(env_file)
        print(f"✅ Loaded environment from {env_file}")
    else:
        print(f"⚠️  No .env file found at {env_file}")
except ImportError:
    print("⚠️  python-dotenv not installed")

import psycopg
from pymongo import MongoClient
from backend_api.app.config import get_config


class Colors:
    """ANSI color codes for terminal output"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


class DatabaseInitializer:
    """Initialize PostgreSQL and MongoDB databases"""
    
    def __init__(self):
        self.config = get_config()
        self.pg_conn = None
        self.mongo_client = None
        self.success_count = 0
        self.error_count = 0
        
    def print_header(self, title: str):
        """Print a formatted header"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{title:^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
    
    def print_section(self, title: str):
        """Print a section separator"""
        print(f"\n{Colors.MAGENTA}{'─'*70}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}{title}{Colors.RESET}")
        print(f"{Colors.MAGENTA}{'─'*70}{Colors.RESET}\n")
    
    def connect_postgresql(self) -> bool:
        """Connect to PostgreSQL database"""
        self.print_section("Connecting to PostgreSQL")
        
        try:
            print(f"{Colors.BLUE}Connection Details:{Colors.RESET}")
            print(f"   Host: {self.config.database.host}")
            print(f"   Port: {self.config.database.port}")
            print(f"   Database: {self.config.database.database}")
            print(f"   User: {self.config.database.username}")
            
            self.pg_conn = psycopg.connect(
                self.config.database.connection_string,
                autocommit=True,
                connect_timeout=10
            )
            
            # Get version
            cursor = self.pg_conn.execute("SELECT version()")
            version = cursor.fetchone()[0].split(',')[0]
            
            print(f"\n{Colors.GREEN}✅ Connected to PostgreSQL{Colors.RESET}")
            print(f"   {version}")
            self.success_count += 1
            return True
            
        except Exception as e:
            print(f"\n{Colors.RED}❌ Failed to connect to PostgreSQL{Colors.RESET}")
            print(f"   Error: {e}")
            self.error_count += 1
            return False
    
    def connect_mongodb(self) -> bool:
        """Connect to MongoDB database"""
        self.print_section("Connecting to MongoDB")
        
        try:
            print(f"{Colors.BLUE}Connection Details:{Colors.RESET}")
            print(f"   URI: {self.config.mongo.uri}")
            print(f"   Database: {self.config.mongo.db_name}")
            
            self.mongo_client = MongoClient(
                self.config.mongo.uri,
                serverSelectionTimeoutMS=10000
            )
            
            # Test connection
            self.mongo_client.admin.command("ping")
            server_info = self.mongo_client.server_info()
            
            print(f"\n{Colors.GREEN}✅ Connected to MongoDB{Colors.RESET}")
            print(f"   Version: {server_info['version']}")
            self.success_count += 1
            return True
            
        except Exception as e:
            print(f"\n{Colors.RED}❌ Failed to connect to MongoDB{Colors.RESET}")
            print(f"   Error: {e}")
            self.error_count += 1
            return False
    
    def create_postgresql_tables(self):
        """Create all PostgreSQL tables"""
        self.print_section("Creating PostgreSQL Tables")
        
        cursor = self.pg_conn.cursor()
        
        tables = [
            {
                'name': 'payments',
                'sql': """
                    CREATE TABLE IF NOT EXISTS payments (
                        payment_id TEXT PRIMARY KEY,
                        transaction_id TEXT,
                        billing_amount_cents INTEGER NOT NULL,
                        billing_currency TEXT NOT NULL DEFAULT 'INR',
                        payment_timestamp TIMESTAMPTZ NOT NULL,
                        CONSTRAINT chk_payments_currency 
                            CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'))
                    );
                """,
                'indexes': [
                    "CREATE INDEX IF NOT EXISTS idx_payments_timestamp ON payments(payment_timestamp);"
                ]
            },
            {
                'name': 'parking_slot',
                'sql': """
                    CREATE TABLE IF NOT EXISTS parking_slot (
                        slot_id TEXT PRIMARY KEY,
                        status TEXT NOT NULL,
                        assigned_session_id TEXT,
                        location TEXT,
                        is_accessible BOOLEAN DEFAULT FALSE,
                        has_ev_charging BOOLEAN DEFAULT FALSE,
                        floor TEXT,
                        CONSTRAINT chk_parking_slot_status 
                            CHECK (status IN ('available', 'assigned', 'occupied', 'maintenance'))
                    );
                """,
                'indexes': [
                    "CREATE INDEX IF NOT EXISTS idx_parking_slot_status ON parking_slot(status);"
                ]
            },
            {
                'name': 'sessions',
                'sql': """
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        driver_face_id TEXT,
                        plate_number TEXT,
                        start_timestamp TIMESTAMPTZ NOT NULL,
                        end_timestamp TIMESTAMPTZ,
                        status TEXT NOT NULL,
                        telegram_user_id TEXT,
                        slot_id TEXT,
                        is_paid BOOLEAN DEFAULT FALSE,
                        payment_id TEXT,
                        billing_amount_cents INTEGER,
                        billing_currency TEXT DEFAULT 'INR',
                        CONSTRAINT fk_sessions_parking
                            FOREIGN KEY (slot_id) REFERENCES parking_slot(slot_id)
                            ON DELETE SET NULL,
                        CONSTRAINT fk_sessions_payment
                            FOREIGN KEY (payment_id) REFERENCES payments(payment_id)
                            ON DELETE SET NULL,
                        CONSTRAINT chk_sessions_status 
                            CHECK (status IN ('created', 'telegram_linked', 'allocated', 'parked', 'exiting', 'completed')),
                        CONSTRAINT chk_sessions_currency 
                            CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'))
                    );
                """,
                'indexes': [
                    "CREATE INDEX IF NOT EXISTS idx_sessions_plate_number ON sessions(plate_number);",
                    "CREATE INDEX IF NOT EXISTS idx_sessions_telegram_user ON sessions(telegram_user_id);",
                    "CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions(status);",
                    "CREATE INDEX IF NOT EXISTS idx_sessions_start_timestamp ON sessions(start_timestamp);"
                ]
            },
            {
                'name': 'people_info',
                'sql': """
                    CREATE TABLE IF NOT EXISTS people_info (
                        session_id TEXT NOT NULL,
                        face_id TEXT NOT NULL,
                        PRIMARY KEY (session_id, face_id),
                        CONSTRAINT fk_people_session FOREIGN KEY (session_id)
                            REFERENCES sessions(session_id) ON DELETE CASCADE
                    );
                """
            },
            {
                'name': 'vehicle_info',
                'sql': """
                    CREATE TABLE IF NOT EXISTS vehicle_info (
                        vehicle_id TEXT PRIMARY KEY,
                        session_id TEXT NOT NULL,
                        vehicle_plate_number TEXT NOT NULL,
                        vehicle_description TEXT,
                        CONSTRAINT fk_vehicle_session FOREIGN KEY (session_id)
                            REFERENCES sessions(session_id) ON DELETE CASCADE
                    );
                """,
                'indexes': [
                    "CREATE INDEX IF NOT EXISTS idx_vehicle_plate_number ON vehicle_info(vehicle_plate_number);"
                ]
            },
            {
                'name': 'cameras',
                'sql': """
                    CREATE TABLE IF NOT EXISTS cameras (
                        camera_id TEXT PRIMARY KEY,
                        location TEXT NOT NULL,
                        access_url TEXT,
                        camera_type TEXT NOT NULL
                    );
                """
            },
            {
                'name': 'anomaly_alert',
                'sql': """
                    CREATE TABLE IF NOT EXISTS anomaly_alert (
                        anomaly_id TEXT PRIMARY KEY,
                        anomaly_name TEXT NOT NULL,
                        timestamp TIMESTAMPTZ NOT NULL,
                        anomaly_details TEXT
                    );
                """,
                'indexes': [
                    "CREATE INDEX IF NOT EXISTS idx_anomaly_timestamp ON anomaly_alert(timestamp);"
                ]
            },
            {
                'name': 'theft_alert',
                'sql': """
                    CREATE TABLE IF NOT EXISTS theft_alert (
                        theft_id TEXT PRIMARY KEY,
                        face_ids TEXT[] NOT NULL,
                        camera_id TEXT NOT NULL,
                        timestamp TIMESTAMPTZ NOT NULL,
                        vehicle_id TEXT,
                        CONSTRAINT fk_theft_camera FOREIGN KEY (camera_id)
                            REFERENCES cameras(camera_id) ON DELETE CASCADE,
                        CONSTRAINT fk_theft_vehicle FOREIGN KEY (vehicle_id)
                            REFERENCES vehicle_info(vehicle_id) ON DELETE SET NULL
                    );
                """
            },
            {
                'name': 'security_info',
                'sql': """
                    CREATE TABLE IF NOT EXISTS security_info (
                        security_email TEXT PRIMARY KEY,
                        security_name TEXT
                    );
                """
            }
        ]
        
        # Create tables
        for table_def in tables:
            try:
                cursor.execute(table_def['sql'])
                print(f"{Colors.GREEN}✅ Created table: {table_def['name']}{Colors.RESET}")
                self.success_count += 1
                
                # Create indexes if any
                if 'indexes' in table_def:
                    for idx_sql in table_def['indexes']:
                        cursor.execute(idx_sql)
                    print(f"   📇 Created {len(table_def['indexes'])} index(es)")
                    
            except Exception as e:
                print(f"{Colors.RED}❌ Failed to create table: {table_def['name']}{Colors.RESET}")
                print(f"   Error: {e}")
                self.error_count += 1
        
        # Add special FK constraint for theft_alert -> anomaly_alert
        try:
            cursor.execute("""
                ALTER TABLE theft_alert
                ADD CONSTRAINT IF NOT EXISTS fk_theft_anomaly
                FOREIGN KEY (theft_id)
                REFERENCES anomaly_alert(anomaly_id)
                ON DELETE CASCADE
            """)
            print(f"{Colors.GREEN}✅ Added FK constraint: theft_alert -> anomaly_alert{Colors.RESET}")
        except Exception as e:
            # Constraint might already exist
            if "already exists" not in str(e).lower():
                print(f"{Colors.YELLOW}⚠️  FK constraint warning: {e}{Colors.RESET}")
    
    def create_mongodb_collections(self):
        """Create MongoDB collections and indexes"""
        self.print_section("Creating MongoDB Collections")
        
        db = self.mongo_client[self.config.mongo.db_name]
        
        # Chat collection
        try:
            chat_collection = db[self.config.mongo.chat_collection]
            
            # Create indexes
            chat_collection.create_index("telegram_user_id")
            chat_collection.create_index("sessions.session_id")
            
            print(f"{Colors.GREEN}✅ Created collection: {self.config.mongo.chat_collection}{Colors.RESET}")
            print(f"   📇 Created indexes:")
            print(f"      • telegram_user_id")
            print(f"      • sessions.session_id")
            
            self.success_count += 1
        except Exception as e:
            print(f"{Colors.RED}❌ Failed to create MongoDB collection{Colors.RESET}")
            print(f"   Error: {e}")
            self.error_count += 1
    
    def verify_postgresql_schema(self):
        """Verify PostgreSQL schema"""
        self.print_section("Verifying PostgreSQL Schema")
        
        cursor = self.pg_conn.cursor()
        
        # Get all tables
        cursor.execute("""
            SELECT table_name, 
                   (SELECT COUNT(*) 
                    FROM information_schema.columns 
                    WHERE table_name = t.table_name) as column_count
            FROM information_schema.tables t
            WHERE table_schema = 'public'
            ORDER BY table_name
        """)
        
        tables = cursor.fetchall()
        
        print(f"{Colors.BLUE}📋 Tables Created: {len(tables)}{Colors.RESET}\n")
        
        for table_name, col_count in tables:
            # Get constraints
            cursor.execute(f"""
                SELECT constraint_type, COUNT(*)
                FROM information_schema.table_constraints
                WHERE table_name = '{table_name}'
                GROUP BY constraint_type
            """)
            constraints = dict(cursor.fetchall())
            
            pk = constraints.get('PRIMARY KEY', 0)
            fk = constraints.get('FOREIGN KEY', 0)
            chk = constraints.get('CHECK', 0)
            
            print(f"{Colors.CYAN}• {table_name:<20}{Colors.RESET} "
                  f"Columns: {col_count:>2}  "
                  f"PK: {pk}  FK: {fk}  Check: {chk}")
        
        # Get total indexes
        cursor.execute("""
            SELECT COUNT(*) 
            FROM pg_indexes 
            WHERE schemaname = 'public'
        """)
        index_count = cursor.fetchone()[0]
        
        print(f"\n{Colors.GREEN}✅ Total Indexes: {index_count}{Colors.RESET}")
    
    def verify_mongodb_schema(self):
        """Verify MongoDB schema"""
        self.print_section("Verifying MongoDB Schema")
        
        db = self.mongo_client[self.config.mongo.db_name]
        collections = db.list_collection_names()
        
        print(f"{Colors.BLUE}📋 Collections: {len(collections)}{Colors.RESET}\n")
        
        for coll_name in collections:
            coll = db[coll_name]
            doc_count = coll.count_documents({})
            indexes = list(coll.list_indexes())
            
            print(f"{Colors.CYAN}• {coll_name:<30}{Colors.RESET}")
            print(f"   Documents: {doc_count}")
            print(f"   Indexes: {len(indexes)}")
            
            for idx in indexes:
                idx_name = idx.get('name', 'unnamed')
                idx_keys = list(idx.get('key', {}).keys())
                print(f"      - {idx_name}: {', '.join(idx_keys)}")
    
    def print_summary(self):
        """Print initialization summary"""
        self.print_header("Initialization Summary")
        
        total = self.success_count + self.error_count
        success_rate = (self.success_count / total * 100) if total > 0 else 0
        
        print(f"{Colors.BOLD}Results:{Colors.RESET}")
        print(f"   {Colors.GREEN}✅ Successful: {self.success_count}{Colors.RESET}")
        print(f"   {Colors.RED}❌ Failed: {self.error_count}{Colors.RESET}")
        print(f"   {Colors.CYAN}📊 Success Rate: {success_rate:.1f}%{Colors.RESET}")
        
        if self.error_count == 0:
            print(f"\n{Colors.GREEN}{Colors.BOLD}🎉 All databases initialized successfully!{Colors.RESET}")
        else:
            print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠️  Initialization completed with {self.error_count} error(s){Colors.RESET}")
    
    def run(self):
        """Run the initialization process"""
        self.print_header("Database Initialization Script")
        
        print(f"{Colors.BLUE}Timestamp: {datetime.now().isoformat()}{Colors.RESET}")
        print(f"{Colors.BLUE}Project: Parking Management System{Colors.RESET}")
        
        try:
            # Connect to databases
            pg_connected = self.connect_postgresql()
            mongo_connected = self.connect_mongodb()
            
            # Create PostgreSQL schema
            if pg_connected:
                self.create_postgresql_tables()
                self.verify_postgresql_schema()
            else:
                print(f"\n{Colors.RED}⚠️  Skipping PostgreSQL table creation (not connected){Colors.RESET}")
            
            # Create MongoDB collections
            if mongo_connected:
                self.create_mongodb_collections()
                self.verify_mongodb_schema()
            else:
                print(f"\n{Colors.RED}⚠️  Skipping MongoDB collection creation (not connected){Colors.RESET}")
            
            # Print summary
            self.print_summary()
            
            return self.error_count == 0
            
        except KeyboardInterrupt:
            print(f"\n\n{Colors.YELLOW}⚠️  Initialization interrupted by user{Colors.RESET}")
            return False
        except Exception as e:
            print(f"\n\n{Colors.RED}❌ Initialization failed with unexpected error:{Colors.RESET}")
            print(f"   {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            # Close connections
            if self.pg_conn:
                self.pg_conn.close()
                print(f"\n{Colors.BLUE}Closed PostgreSQL connection{Colors.RESET}")
            if self.mongo_client:
                self.mongo_client.close()
                print(f"{Colors.BLUE}Closed MongoDB connection{Colors.RESET}")


def main():
    """Main entry point"""
    initializer = DatabaseInitializer()
    success = initializer.run()
    
    print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}\n")
    
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
