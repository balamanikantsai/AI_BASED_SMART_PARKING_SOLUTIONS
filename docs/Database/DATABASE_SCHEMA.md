# Database Schema Documentation

## Overview

This document describes the database schema for the Parking Management System. The system uses two databases:
- **PostgreSQL 17.4**: Primary OLTP database for all transactional data
- **MongoDB 8.0.9**: Document store for chat conversations

## Database Connection Details

### PostgreSQL
- **Host**: 127.0.0.1
- **Port**: 5432
- **Database**: parking_db
- **User**: parking_manager
- **Password**: Parking@7812 (URL-encoded as `Parking%407812` in connection strings)

### MongoDB
- **URI**: mongodb://localhost:27017
- **Database**: smart_parking
- **Collection**: chat

---

## PostgreSQL Table Schemas

### 1. parking_slot
**Purpose**: Manages parking space inventory
```sql
CREATE TABLE parking_slot (
    slot_id TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'available',
    assigned_session_id TEXT DEFAULT NULL,
    location TEXT DEFAULT 'not entered',
    CONSTRAINT chk_parking_slot_status 
        CHECK (status IN ('available', 'assigned', 'occupied', 'maintenance'))
);

CREATE INDEX idx_parking_slot_status ON parking_slot(status);
```

---

### 2. payments
**Purpose**: Records payment transactions
```sql
CREATE TABLE payments (
    transaction_id TEXT PRIMARY KEY,
    billing_amount_cents INTEGER NOT NULL,
    billing_currency TEXT NOT NULL DEFAULT 'INR',
    payment_timestamp TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_payments_currency 
        CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'))
);

CREATE INDEX idx_payments_timestamp ON payments(payment_timestamp);
```

---

### 3. sessions
**Purpose**: Tracks parking sessions from entry to exit
```sql
CREATE TABLE sessions (
    session_id BIGSERIAL PRIMARY KEY,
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

CREATE INDEX idx_sessions_plate_number ON sessions(vehicle_plate_number);
CREATE INDEX idx_sessions_telegram_user ON sessions(telegram_user_id);
CREATE INDEX idx_sessions_status ON sessions(status);
```

---

### 4. people_info
**Purpose**: Tracks allowed faces for each session
```sql
CREATE TABLE people_info (
    session_id BIGINT NOT NULL,
    face_id TEXT NOT NULL,
    PRIMARY KEY (session_id, face_id),
    CONSTRAINT fk_people_session 
        FOREIGN KEY (session_id) REFERENCES sessions(session_id) 
        ON DELETE CASCADE
);
```

---

### 5. anomaly_alert
**Purpose**: Generic anomaly detection records
```sql
CREATE TABLE anomaly_alert (
    anomaly_id TEXT PRIMARY KEY,
    anomaly_name TEXT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    anomaly_details TEXT
);

CREATE INDEX idx_anomaly_timestamp ON anomaly_alert(timestamp);
```

---

## MongoDB Schema

### Collection: chat
**Purpose**: Stores Telegram bot conversation history
**Document Structure**:
```javascript
{
  _id: ObjectId,
  telegram_user_id: String,
  sessions: [
    {
      session_id: String,
      messages: [
        {
          role: String, // 'user' or 'bot'
          message: String,
          timestamp: ISODate
        }
      ]
    }
  ]
}
```
**Indexes**:
- `_id` (default)
- `telegram_user_id`
- `sessions.session_id`

---
**Document Version**: 2.0
**Last Updated**: 2025-11-03
**Schema Version**: v2.0.0
