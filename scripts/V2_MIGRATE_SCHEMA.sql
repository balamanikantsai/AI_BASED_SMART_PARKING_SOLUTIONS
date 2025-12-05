-- =============================================================================
-- Schema Migration Script: V2
-- Description: Drops all old tables and creates the new, simplified schema.
-- Author: GitHub Copilot
-- Generated on: 2025-11-03
-- =============================================================================

-- Connect to the target database before running this script.
-- psql -h 127.0.0.1 -p 5432 -U parking_manager -d parking_db

-- =============================================================================
-- STEP 1: DROP OLD TABLES
--
-- We use 'CASCADE' to automatically handle all foreign key dependencies
-- and remove the tables in any order.
-- =============================================================================

\echo 'STEP 1: Dropping old tables...'

DROP TABLE IF EXISTS security_info CASCADE;
DROP TABLE IF EXISTS theft_alert CASCADE;
DROP TABLE IF EXISTS cameras CASCADE;
DROP TABLE IF EXISTS vehicle_info CASCADE;
DROP TABLE IF EXISTS people_info CASCADE;
DROP TABLE IF EXISTS sessions CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS parking_slot CASCADE;
DROP TABLE IF EXISTS anomaly_alert CASCADE;

\echo '...Old tables dropped successfully.'

-- =============================================================================
-- STEP 2: CREATE NEW TABLES
--
-- Creates the new V2 schema as confirmed.
-- =============================================================================

\echo 'STEP 2: Creating new V2 tables...'

-- Table: parking_slot
CREATE TABLE parking_slot (
    slot_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'available',
    assigned_session_id BIGINT DEFAULT NULL, -- Changed to BIGINT
    location TEXT DEFAULT 'not entered',
    CONSTRAINT chk_parking_slot_status 
        CHECK (status IN ('available', 'assigned', 'occupied', 'maintenance'))
);
\echo '...created table: parking_slot'

-- Table: payments
CREATE TABLE payments (
    transaction_id TEXT PRIMARY KEY,
    billing_amount_cents INTEGER NOT NULL,
    billing_currency TEXT NOT NULL DEFAULT 'INR',
    payment_timestamp TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_payments_currency 
        CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'))
);
\echo '...created table: payments'

-- Table: sessions
CREATE TABLE sessions (
    session_id BIGSERIAL PRIMARY KEY, -- Changed to BIGSERIAL for auto-incrementing ID
    start_timestamp TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    end_timestamp TIMESTAMPTZ,
    telegram_user_id TEXT,
    transaction_id TEXT,
    status TEXT NOT NULL DEFAULT 'created',
    vehicle_plate_number TEXT NOT NULL,
    slot_id TEXT,
    CONSTRAINT fk_sessions_parking
        FOREIGN KEY (slot_id) REFERENCES parking_slot(slot_id)
        ON DELETE SET NULL,
    CONSTRAINT fk_sessions_payment
        FOREIGN KEY (transaction_id) REFERENCES payments(transaction_id)
        ON DELETE SET NULL,
    CONSTRAINT chk_sessions_status 
        CHECK (status IN ('created', 'telegram_linked', 'parked', 'exiting', 'completed'))
);
\echo '...created table: sessions'

-- Table: people_info
CREATE TABLE people_info (
    session_id BIGINT NOT NULL,
    face_id TEXT NOT NULL,
    confidence REAL,                          -- stores face detection confidence (e.g., 0.997)
    embedding DOUBLE PRECISION[],              -- stores facial embedding as an array of floats
    
    PRIMARY KEY (session_id, face_id),
    
    CONSTRAINT fk_people_session 
        FOREIGN KEY (session_id) 
        REFERENCES sessions(session_id) 
        ON DELETE CASCADE
);
\echo '...created table: people_info'

-- Table: anomaly_alert
CREATE TABLE anomaly_alert (
    anomaly_id TEXT PRIMARY KEY,
    anomaly_name TEXT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    anomaly_details TEXT
);
\echo '...created table: anomaly_alert'

\echo 'New V2 tables created successfully.'

-- =============================================================================
-- STEP 3: CREATE INDEXES
--
-- Adds indexes to the new tables for better query performance.
-- =============================================================================

\echo 'STEP 3: Creating indexes...'

CREATE INDEX idx_parking_slot_status ON parking_slot(status);
CREATE INDEX idx_sessions_plate_number ON sessions(vehicle_plate_number);
CREATE INDEX idx_sessions_telegram_user ON sessions(telegram_user_id);
CREATE INDEX idx_sessions_status ON sessions(status);
CREATE INDEX idx_payments_timestamp ON payments(payment_timestamp);
CREATE INDEX idx_anomaly_timestamp ON anomaly_alert(timestamp);

\echo '...Indexes created successfully.'

\echo 'PostgreSQL schema migration to V2 is complete.'

-- =============================================================================
-- MongoDB Migration Steps (To be run separately in a Mongo shell)
--
-- 1. Connect to MongoDB:
--    mongosh "mongodb://localhost:27017"
--
-- 2. Switch to the database:
--    use smart_parking;
--
-- 3. Drop the old collection:
--    db.chat.drop();
--
-- 4. Create the new collection (optional, as it's created on first insert):
--    db.createCollection("chat");
--
-- 5. Create indexes for the new collection:
--    db.chat.createIndex({ "telegram_user_id": 1 });
--    db.chat.createIndex({ "sessions.session_id": 1 });
--  & "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h 127.0.0.1 -p 5432 -U parking_manager -d parking_db -f "C:\Users\perso\OneDrive\Documents\Capstone\scripts\V2_MIGRATE_SCHEMA.sql"
-- =============================================================================
