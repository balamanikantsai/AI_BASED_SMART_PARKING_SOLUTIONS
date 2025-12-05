-- =============================================================================
-- Intrusion Detection System - SQLite Database Schema
-- Description: SQLite-compatible schema for the vehicle intrusion detection system.
-- Author: GitHub Copilot
-- Generated on: 2025-11-08
-- =============================================================================

-- =============================================================================
-- STEP 1: CREATE TABLES
-- =============================================================================

-- Table: parking_slot
CREATE TABLE parking_slot (
    slot_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'available',
    assigned_session_id INTEGER,
    location TEXT DEFAULT 'not entered',
    CONSTRAINT chk_parking_slot_status 
        CHECK (status IN ('available', 'assigned', 'occupied', 'maintenance'))
);

-- Table: payments
CREATE TABLE payments (
    transaction_id TEXT PRIMARY KEY,
    billing_amount_cents INTEGER NOT NULL,
    billing_currency TEXT NOT NULL DEFAULT 'INR',
    payment_timestamp TEXT NOT NULL, -- Storing as TEXT in ISO8601 format
    CONSTRAINT chk_payments_currency 
        CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'))
);

-- Table: sessions
CREATE TABLE sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT, -- AUTOINCREMENT for SQLite
    start_timestamp TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now')),
    end_timestamp TEXT,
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

-- Table: people_info
CREATE TABLE people_info (
    session_id INTEGER NOT NULL,
    face_id TEXT NOT NULL,
    confidence REAL,
    embedding BLOB, -- Storing embedding as BLOB for binary data
    
    PRIMARY KEY (session_id, face_id),
    
    CONSTRAINT fk_people_session 
        FOREIGN KEY (session_id) 
        REFERENCES sessions(session_id) 
        ON DELETE CASCADE
);

-- Table: anomaly_alert
CREATE TABLE anomaly_alert (
    anomaly_id TEXT PRIMARY KEY,
    anomaly_name TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    anomaly_details TEXT
);

-- =============================================================================
-- STEP 2: CREATE INDEXES
-- =============================================================================

CREATE INDEX idx_parking_slot_status ON parking_slot(status);
CREATE INDEX idx_sessions_plate_number ON sessions(vehicle_plate_number);
CREATE INDEX idx_sessions_telegram_user ON sessions(telegram_user_id);
CREATE INDEX idx_sessions_status ON sessions(status);
CREATE INDEX idx_payments_timestamp ON payments(payment_timestamp);
CREATE INDEX idx_anomaly_timestamp ON anomaly_alert(timestamp);
