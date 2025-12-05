-- ==================================================
-- Smart Parking System - PostgreSQL Setup Script
-- ==================================================
-- Author: AI Assistant
-- Date: 2025-10-08
-- Description: Creates database, users, and sets permissions
-- ==================================================
-- INSTRUCTIONS:
-- 1. Edit the passwords below (search for CHANGE_THIS)
-- 2. Run as PostgreSQL superuser:
--    psql -U postgres -f scripts/setup_postgresql.sql
-- ==================================================

\echo '=============================================='
\echo 'Starting Smart Parking System DB Setup...'
\echo '=============================================='

-- ==================================================
-- STEP 1: Create Database
-- ==================================================
\echo ''
\echo '[1/5] Creating database...'

-- Drop existing database if exists (WARNING: This deletes all data!)
-- Comment out the next line if you want to keep existing data
DROP DATABASE IF EXISTS parking_db;

-- Create fresh database
CREATE DATABASE parking_db
    WITH 
    ENCODING = 'UTF8'
    LC_COLLATE = 'English_United States.1252'
    LC_CTYPE = 'English_United States.1252'
    TEMPLATE = template0;

\echo '✅ Database "parking_db" created'

-- ==================================================
-- STEP 2: Create Users
-- ==================================================
\echo ''
\echo '[2/5] Creating users...'

-- Drop existing users if they exist
DROP USER IF EXISTS parking_admin;
DROP USER IF EXISTS parking_app;
DROP USER IF EXISTS parking_reader;

-- ⚠️ IMPORTANT: Change these passwords before running!
-- Admin user - Full access for database maintenance
CREATE USER parking_admin WITH 
    PASSWORD 'parking_admin'
    CREATEDB
    CREATEROLE;

-- Application user - Read/Write for backend API
CREATE USER parking_app WITH 
    PASSWORD 'parking_app'
    NOCREATEDB
    NOCREATEROLE;

-- Reader user - Read-only for analytics
CREATE USER parking_reader WITH 
    PASSWORD 'parking_reader'
    NOCREATEDB
    NOCREATEROLE;

\echo '✅ Users created: parking_admin, parking_app, parking_reader'

-- ==================================================
-- STEP 3: Grant Database-Level Privileges
-- ==================================================
\echo ''
\echo '[3/5] Granting database-level privileges...'

-- Admin gets full access
GRANT ALL PRIVILEGES ON DATABASE parking_db TO parking_admin;

-- App user can connect and use database
GRANT CONNECT ON DATABASE parking_db TO parking_app;

-- Reader can connect (read-only access to be set later)
GRANT CONNECT ON DATABASE parking_db TO parking_reader;

\echo '✅ Database privileges granted'

-- ==================================================
-- STEP 4: Connect to Database and Set Schema Privileges
-- ==================================================
\echo ''
\echo '[4/5] Setting schema privileges...'

-- Switch to the parking_db database
\c parking_db

-- Grant usage on public schema to all users
GRANT USAGE ON SCHEMA public TO parking_app;
GRANT USAGE ON SCHEMA public TO parking_reader;
GRANT ALL PRIVILEGES ON SCHEMA public TO parking_admin;

-- Allow parking_app to create tables
GRANT CREATE ON SCHEMA public TO parking_app;

-- Grant parking_app full access to all existing tables
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO parking_app;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO parking_app;
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public TO parking_app;

-- Grant parking_reader read-only access to all existing tables
GRANT SELECT ON ALL TABLES IN SCHEMA public TO parking_reader;

-- Grant parking_admin full access to everything
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO parking_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO parking_admin;
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public TO parking_admin;

\echo '✅ Schema privileges set for existing objects'

-- ==================================================
-- STEP 5: Set Default Privileges for Future Objects
-- ==================================================
\echo ''
\echo '[5/5] Setting default privileges for future objects...'

-- When postgres or parking_admin creates new tables, grant access automatically

-- For parking_app (full CRUD access on future tables)
ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT ALL PRIVILEGES ON TABLES TO parking_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT ALL PRIVILEGES ON SEQUENCES TO parking_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT ALL PRIVILEGES ON FUNCTIONS TO parking_app;

-- For parking_reader (read-only on future tables)
ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT SELECT ON TABLES TO parking_reader;

-- For parking_admin (full access on future objects)
ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT ALL PRIVILEGES ON TABLES TO parking_admin;

ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT ALL PRIVILEGES ON SEQUENCES TO parking_admin;

ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT ALL PRIVILEGES ON FUNCTIONS TO parking_admin;

\echo '✅ Default privileges set for future objects'

-- ==================================================
-- Summary and Verification
-- ==================================================
\echo ''
\echo '=============================================='
\echo '✅ Setup Complete!'
\echo '=============================================='
\echo ''
\echo 'Database Information:'
\echo '  Name: parking_db'
\echo '  Encoding: UTF8'
\echo ''
\echo 'Users Created:'
\echo '  1. parking_admin  - Full access (admin tasks)'
\echo '  2. parking_app    - Read/Write (application)'
\echo '  3. parking_reader - Read-only (analytics)'
\echo ''
\echo '⚠️  IMPORTANT SECURITY STEPS:'
\echo '  1. Change default passwords immediately!'
\echo '  2. Update .env file with connection string'
\echo '  3. Keep passwords secure and never commit to git'
\echo ''
\echo 'Connection Strings for .env:'
\echo '  # Admin (full access)'
\echo '  DATABASE_URL=postgresql://parking_admin:CHANGE_THIS_ADMIN_PASSWORD_123@localhost:5432/parking_db'
\echo ''
\echo '  # Application (recommended)'
\echo '  DATABASE_URL=postgresql://parking_app:CHANGE_THIS_APP_PASSWORD_456@localhost:5432/parking_db'
\echo ''
\echo '  # Read-only'
\echo '  DATABASE_URL=postgresql://parking_reader:CHANGE_THIS_READER_PASSWORD_789@localhost:5432/parking_db'
\echo ''
\echo '=============================================='

-- Display users
\echo ''
\echo 'All PostgreSQL Users:'
\du

-- Display databases
\echo ''
\echo 'All Databases:'
\l

-- Display current connection info
\echo ''
\echo 'Current Connection:'
\conninfo

\echo ''
\echo '=============================================='
\echo 'Next Steps:'
\echo '1. Change passwords: ALTER USER parking_app WITH PASSWORD ''new_password'';'
\echo '2. Update .env file with DATABASE_URL'
\echo '3. Test connection: psql -U parking_app -d parking_db'
\echo '4. Run: python test\general_tests\test_system_requirements.py'
\echo '=============================================='
\echo ''
