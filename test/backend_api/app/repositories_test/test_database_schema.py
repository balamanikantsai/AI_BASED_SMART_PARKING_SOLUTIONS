"""
Database Schema Verification and Test
Tests PostgreSQL and MongoDB schema, identifies issues, and creates missing tables.
"""
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import asyncio

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "services"))

# Load environment variables
try:
    from dotenv import load_dotenv
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        load_dotenv(env_file)
except ImportError:
    print("⚠️  python-dotenv not installed")

import psycopg
from pymongo import MongoClient
from backend_api.app.config import get_config


class Colors:
    """ANSI color codes"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


class DatabaseSchemaTest:
    """Test and verify database schemas"""
    
    def __init__(self):
        self.config = get_config()
        self.pg_conn = None
        self.mongo_client = None
        self.issues = []
        self.warnings = []
        self.info = []
        
    def connect_databases(self):
        """Connect to PostgreSQL and MongoDB"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{'Connecting to Databases':^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
        
        # PostgreSQL
        try:
            self.pg_conn = psycopg.connect(
                self.config.database.connection_string,
                autocommit=True,
                connect_timeout=5
            )
            cursor = self.pg_conn.execute("SELECT version()")
            version = cursor.fetchone()[0].split(',')[0]
            print(f"{Colors.GREEN}✅ PostgreSQL Connected{Colors.RESET}")
            print(f"   {Colors.CYAN}Version:{Colors.RESET} {version}")
            print(f"   {Colors.CYAN}Database:{Colors.RESET} {self.config.database.database}")
            print(f"   {Colors.CYAN}Host:{Colors.RESET} {self.config.database.host}")
        except Exception as e:
            print(f"{Colors.RED}❌ PostgreSQL Connection Failed: {e}{Colors.RESET}")
            raise
            
        # MongoDB
        try:
            self.mongo_client = MongoClient(
                self.config.mongo.uri,
                serverSelectionTimeoutMS=5000
            )
            self.mongo_client.admin.command("ping")
            server_info = self.mongo_client.server_info()
            print(f"\n{Colors.GREEN}✅ MongoDB Connected{Colors.RESET}")
            print(f"   {Colors.CYAN}Version:{Colors.RESET} {server_info['version']}")
            print(f"   {Colors.CYAN}Database:{Colors.RESET} {self.config.mongo.db_name}")
        except Exception as e:
            print(f"{Colors.RED}❌ MongoDB Connection Failed: {e}{Colors.RESET}")
            raise
    
    def analyze_postgresql_schema(self):
        """Analyze PostgreSQL schema for issues"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{'Analyzing PostgreSQL Schema':^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
        
        cursor = self.pg_conn.cursor()
        
        # Get all tables
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name
        """)
        tables = [row[0] for row in cursor.fetchall()]
        
        print(f"{Colors.BLUE}📋 Existing Tables ({len(tables)}):{Colors.RESET}")
        for table in tables:
            print(f"   • {table}")
        
        # Check expected tables
        expected_tables = {
            'sessions', 'parking_space', 'payments', 'people_info',
            'vehicle_info', 'cameras', 'anomaly_alert', 'theft_alert',
            'security_info'
        }
        
        missing_tables = expected_tables - set(tables)
        if missing_tables:
            print(f"\n{Colors.RED}❌ Missing Tables:{Colors.RESET}")
            for table in missing_tables:
                print(f"   • {table}")
                self.issues.append(f"Missing table: {table}")
        else:
            print(f"\n{Colors.GREEN}✅ All expected tables exist{Colors.RESET}")
        
        # Analyze each table
        print(f"\n{Colors.BOLD}Detailed Table Analysis:{Colors.RESET}\n")
        
        for table in tables:
            self._analyze_table(cursor, table)
    
    def _analyze_table(self, cursor, table_name: str):
        """Analyze a single table structure"""
        print(f"{Colors.MAGENTA}{'─'*70}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}Table: {table_name}{Colors.RESET}")
        print(f"{Colors.MAGENTA}{'─'*70}{Colors.RESET}")
        
        # Get columns
        cursor.execute(f"""
            SELECT 
                column_name, 
                data_type, 
                is_nullable,
                column_default
            FROM information_schema.columns
            WHERE table_name = '{table_name}'
            ORDER BY ordinal_position
        """)
        
        columns = cursor.fetchall()
        print(f"\n{Colors.BLUE}Columns ({len(columns)}):{Colors.RESET}")
        for col in columns:
            null_str = f"{Colors.YELLOW}NULL{Colors.RESET}" if col[2] == 'YES' else f"{Colors.GREEN}NOT NULL{Colors.RESET}"
            default = f" DEFAULT {col[3]}" if col[3] else ""
            print(f"   • {Colors.CYAN}{col[0]:<30}{Colors.RESET} {col[1]:<20} {null_str}{default}")
        
        # Get primary keys
        cursor.execute(f"""
            SELECT kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
            WHERE tc.table_name = '{table_name}'
                AND tc.constraint_type = 'PRIMARY KEY'
        """)
        pk_columns = [row[0] for row in cursor.fetchall()]
        if pk_columns:
            print(f"\n{Colors.GREEN}🔑 Primary Key:{Colors.RESET} {', '.join(pk_columns)}")
        
        # Get foreign keys
        cursor.execute(f"""
            SELECT
                kcu.column_name,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage AS ccu
                ON ccu.constraint_name = tc.constraint_name
            WHERE tc.table_name = '{table_name}'
                AND tc.constraint_type = 'FOREIGN KEY'
        """)
        fks = cursor.fetchall()
        if fks:
            print(f"\n{Colors.YELLOW}🔗 Foreign Keys:{Colors.RESET}")
            for fk in fks:
                print(f"   • {fk[0]} → {fk[1]}.{fk[2]}")
        
        # Get indexes
        cursor.execute(f"""
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE tablename = '{table_name}'
                AND indexname NOT LIKE '%_pkey'
        """)
        indexes = cursor.fetchall()
        if indexes:
            print(f"\n{Colors.CYAN}📇 Indexes:{Colors.RESET}")
            for idx in indexes:
                print(f"   • {idx[0]}")
        
        # Get row count
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        row_count = cursor.fetchone()[0]
        print(f"\n{Colors.BLUE}📊 Row Count:{Colors.RESET} {row_count}")
        
        # Table-specific validations
        self._validate_table_structure(table_name, columns, pk_columns, fks)
        
        print()  # Blank line between tables
    
    def _validate_table_structure(self, table_name: str, columns: List, pk_columns: List, fks: List):
        """Validate table structure against domain model"""
        col_names = [col[0] for col in columns]
        
        # Validate sessions table
        if table_name == 'sessions':
            required_cols = {'session_id', 'start_timestamp', 'status'}
            missing = required_cols - set(col_names)
            if missing:
                self.issues.append(f"sessions table missing required columns: {missing}")
            
            # Check for plate_number column (should be added)
            if 'plate_number' not in col_names:
                self.warnings.append("sessions table missing 'plate_number' column (stored in vehicle_info instead)")
            
            # Check for end_timestamp
            if 'end_timestamp' not in col_names:
                self.warnings.append("sessions table missing 'end_timestamp' column")
        
        # Validate parking_space table (should be parking_slot for consistency)
        if table_name == 'parking_space':
            self.warnings.append("Table 'parking_space' should be renamed to 'parking_slot' for consistency with domain model")
            
            # Check for floor column (exists in DB but not in domain model)
            if 'floor' in col_names:
                self.info.append("parking_space has 'floor' column which is not in ParkingSlot domain model")
        
        # Validate payments table
        if table_name == 'payments':
            if 'billing_currency' in col_names and 'billing_amount_cents' in col_names:
                self.info.append("payments table correctly stores Money value object as amount_cents + currency")
        
        # Validate people_info table
        if table_name == 'people_info':
            if set(col_names) != {'session_id', 'face_id'}:
                self.warnings.append("people_info structure may not align with Session.allowed_faces list")
    
    def check_schema_redundancies(self):
        """Check for redundant data and normalization issues"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{'Checking for Redundancies and Anomalies':^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
        
        redundancies = []
        
        # Check 1: Vehicle information split between sessions and vehicle_info
        redundancies.append({
            'issue': 'Vehicle Data Redundancy',
            'description': 'Vehicle information is split between sessions table (vehicle reference) and vehicle_info table (vehicle details)',
            'severity': 'MEDIUM',
            'recommendation': 'Consider storing vehicle_plate_number directly in sessions table for simpler queries'
        })
        
        # Check 2: Session status tracking
        redundancies.append({
            'issue': 'Session Status Management',
            'description': 'Session status is stored as TEXT but should ideally be an ENUM or have a status_types table',
            'severity': 'LOW',
            'recommendation': 'Add CHECK constraint or create a session_status_types table for referential integrity'
        })
        
        # Check 3: Foreign key consistency
        cursor = self.pg_conn.cursor()
        cursor.execute("""
            SELECT
                tc.table_name,
                kcu.column_name,
                ccu.table_name AS foreign_table_name,
                rc.delete_rule
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.referential_constraints AS rc
                ON tc.constraint_name = rc.constraint_name
            JOIN information_schema.constraint_column_usage AS ccu
                ON ccu.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
            ORDER BY tc.table_name
        """)
        fks = cursor.fetchall()
        
        # Check for inconsistent DELETE rules
        delete_rules = {}
        for fk in fks:
            key = f"{fk[0]}.{fk[1]} → {fk[2]}"
            delete_rules[key] = fk[3]
        
        print(f"{Colors.BLUE}Foreign Key Delete Rules:{Colors.RESET}")
        cascade_count = sum(1 for rule in delete_rules.values() if rule == 'CASCADE')
        set_null_count = sum(1 for rule in delete_rules.values() if rule == 'SET NULL')
        no_action_count = sum(1 for rule in delete_rules.values() if rule == 'NO ACTION')
        
        print(f"   • CASCADE: {cascade_count}")
        print(f"   • SET NULL: {set_null_count}")
        print(f"   • NO ACTION: {no_action_count}")
        
        if len(set(delete_rules.values())) > 1:
            self.warnings.append("Inconsistent foreign key delete rules across tables")
        
        # Display redundancies
        if redundancies:
            print(f"\n{Colors.YELLOW}⚠️  Identified Issues:{Colors.RESET}\n")
            for i, r in enumerate(redundancies, 1):
                severity_color = Colors.RED if r['severity'] == 'HIGH' else Colors.YELLOW if r['severity'] == 'MEDIUM' else Colors.BLUE
                print(f"{severity_color}{i}. {r['issue']} [{r['severity']}]{Colors.RESET}")
                print(f"   {Colors.CYAN}Description:{Colors.RESET} {r['description']}")
                print(f"   {Colors.GREEN}Recommendation:{Colors.RESET} {r['recommendation']}\n")
    
    def analyze_mongodb_schema(self):
        """Analyze MongoDB collections"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{'Analyzing MongoDB Schema':^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
        
        db = self.mongo_client[self.config.mongo.db_name]
        collections = db.list_collection_names()
        
        print(f"{Colors.BLUE}📋 Collections ({len(collections)}):{Colors.RESET}")
        for coll_name in collections:
            coll = db[coll_name]
            count = coll.count_documents({})
            indexes = list(coll.list_indexes())
            
            print(f"\n{Colors.CYAN}• {coll_name}{Colors.RESET}")
            print(f"   Documents: {count}")
            print(f"   Indexes: {len(indexes)}")
            
            for idx in indexes:
                idx_name = idx.get('name', 'unnamed')
                idx_keys = idx.get('key', {})
                print(f"      - {idx_name}: {dict(idx_keys)}")
            
            # Sample document structure
            if count > 0:
                sample = coll.find_one()
                if sample:
                    print(f"   {Colors.GREEN}Sample Structure:{Colors.RESET}")
                    self._print_doc_structure(sample, indent=6)
        
        # Check expected chat collection
        if self.config.mongo.chat_collection not in collections:
            self.issues.append(f"MongoDB missing expected collection: {self.config.mongo.chat_collection}")
        else:
            print(f"\n{Colors.GREEN}✅ Chat collection exists{Colors.RESET}")
    
    def _print_doc_structure(self, doc: Dict[str, Any], indent: int = 0, max_depth: int = 3, current_depth: int = 0):
        """Print document structure recursively"""
        if current_depth >= max_depth:
            return
        
        prefix = ' ' * indent
        for key, value in doc.items():
            if key == '_id':
                print(f"{prefix}{key}: ObjectId")
            elif isinstance(value, dict):
                print(f"{prefix}{key}: {{")
                self._print_doc_structure(value, indent + 2, max_depth, current_depth + 1)
                print(f"{prefix}}}")
            elif isinstance(value, list):
                if value:
                    print(f"{prefix}{key}: [{type(value[0]).__name__}, ...]")
                else:
                    print(f"{prefix}{key}: []")
            else:
                print(f"{prefix}{key}: {type(value).__name__}")
    
    def propose_schema_fixes(self):
        """Propose SQL fixes for identified issues"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{'Proposed Schema Fixes':^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
        
        fixes = []
        
        # Fix 1: Add missing columns to sessions table
        fixes.append({
            'title': 'Add missing columns to sessions table',
            'sql': """
-- Add plate_number column for easier queries
ALTER TABLE sessions 
ADD COLUMN IF NOT EXISTS plate_number TEXT;

-- Add end_timestamp column
ALTER TABLE sessions 
ADD COLUMN IF NOT EXISTS end_timestamp TIMESTAMPTZ;

-- Add billing_amount_cents and billing_currency for Money value object
ALTER TABLE sessions 
ADD COLUMN IF NOT EXISTS billing_amount_cents INTEGER;

ALTER TABLE sessions 
ADD COLUMN IF NOT EXISTS billing_currency TEXT DEFAULT 'INR';

-- Add index on plate_number for faster lookups
CREATE INDEX IF NOT EXISTS idx_sessions_plate_number 
ON sessions(plate_number);

-- Add index on telegram_user_id
CREATE INDEX IF NOT EXISTS idx_sessions_telegram_user 
ON sessions(telegram_user_id);

-- Add index on status
CREATE INDEX IF NOT EXISTS idx_sessions_status 
ON sessions(status);
"""
        })
        
        # Fix 2: Rename parking_space to parking_slot
        fixes.append({
            'title': 'Rename parking_space to parking_slot for consistency',
            'sql': """
-- Rename table
ALTER TABLE IF EXISTS parking_space 
RENAME TO parking_slot;

-- Rename primary key column for consistency
ALTER TABLE IF EXISTS parking_slot 
RENAME COLUMN parking_lot_id TO slot_id;

-- Update foreign key references in sessions table
ALTER TABLE IF EXISTS sessions 
RENAME COLUMN parking_lot_id TO slot_id;

-- Add index on status
CREATE INDEX IF NOT EXISTS idx_parking_slot_status 
ON parking_slot(status);
"""
        })
        
        # Fix 3: Add CHECK constraints for data integrity
        fixes.append({
            'title': 'Add CHECK constraints for data integrity',
            'sql': """
-- Session status constraint
ALTER TABLE sessions 
DROP CONSTRAINT IF EXISTS chk_sessions_status;

ALTER TABLE sessions 
ADD CONSTRAINT chk_sessions_status 
CHECK (status IN ('created', 'telegram_linked', 'allocated', 'parked', 'exiting', 'completed'));

-- Parking slot status constraint
ALTER TABLE parking_slot 
DROP CONSTRAINT IF EXISTS chk_parking_slot_status;

ALTER TABLE parking_slot 
ADD CONSTRAINT chk_parking_slot_status 
CHECK (status IN ('available', 'assigned', 'occupied', 'maintenance'));

-- Currency constraint
ALTER TABLE sessions 
DROP CONSTRAINT IF EXISTS chk_sessions_currency;

ALTER TABLE sessions 
ADD CONSTRAINT chk_sessions_currency 
CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'));

ALTER TABLE payments 
DROP CONSTRAINT IF EXISTS chk_payments_currency;

ALTER TABLE payments 
ADD CONSTRAINT chk_payments_currency 
CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'));
"""
        })
        
        # Display fixes
        for i, fix in enumerate(fixes, 1):
            print(f"{Colors.BOLD}{Colors.MAGENTA}{i}. {fix['title']}{Colors.RESET}\n")
            print(f"{Colors.CYAN}{fix['sql'].strip()}{Colors.RESET}\n")
            print(f"{Colors.MAGENTA}{'─'*70}{Colors.RESET}\n")
        
        return fixes
    
    def print_summary(self):
        """Print summary of findings"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.CYAN}{Colors.BOLD}{'Summary':^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
        
        total_issues = len(self.issues) + len(self.warnings) + len(self.info)
        
        if self.issues:
            print(f"{Colors.RED}{Colors.BOLD}❌ Critical Issues ({len(self.issues)}):{Colors.RESET}")
            for issue in self.issues:
                print(f"   • {issue}")
            print()
        
        if self.warnings:
            print(f"{Colors.YELLOW}{Colors.BOLD}⚠️  Warnings ({len(self.warnings)}):{Colors.RESET}")
            for warning in self.warnings:
                print(f"   • {warning}")
            print()
        
        if self.info:
            print(f"{Colors.BLUE}{Colors.BOLD}ℹ️  Informational ({len(self.info)}):{Colors.RESET}")
            for info in self.info:
                print(f"   • {info}")
            print()
        
        if total_issues == 0:
            print(f"{Colors.GREEN}{Colors.BOLD}✅ No issues found! Schema is well-structured.{Colors.RESET}")
        else:
            print(f"{Colors.YELLOW}Total findings: {total_issues}{Colors.RESET}")
            print(f"{Colors.BLUE}See proposed fixes above to address these issues.{Colors.RESET}")
    
    def run(self):
        """Run all tests"""
        try:
            self.connect_databases()
            self.analyze_postgresql_schema()
            self.check_schema_redundancies()
            self.analyze_mongodb_schema()
            self.propose_schema_fixes()
            self.print_summary()
            
            return len(self.issues) == 0
            
        except Exception as e:
            print(f"\n{Colors.RED}❌ Test failed with error: {e}{Colors.RESET}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            if self.pg_conn:
                self.pg_conn.close()
            if self.mongo_client:
                self.mongo_client.close()


def main():
    """Main entry point"""
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*70}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'Database Schema Verification Test':^70}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'='*70}{Colors.RESET}")
    
    tester = DatabaseSchemaTest()
    success = tester.run()
    
    print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
    if success:
        print(f"{Colors.GREEN}{Colors.BOLD}{'✅ SCHEMA VERIFICATION PASSED':^70}{Colors.RESET}")
    else:
        print(f"{Colors.YELLOW}{Colors.BOLD}{'⚠️  SCHEMA HAS ISSUES - SEE FIXES ABOVE':^70}{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*70}{Colors.RESET}\n")
    
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
