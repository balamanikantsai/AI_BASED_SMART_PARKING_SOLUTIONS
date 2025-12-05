# PostgreSQL Quick Reference - Smart Parking System

## 🚀 Quick Setup (Choose One Method)

### Method 1: Automated PowerShell Script (EASIEST)
```powershell
# Run the automated setup script
.\scripts\setup_postgresql.ps1

# It will:
# ✅ Check PostgreSQL installation
# ✅ Create database and users
# ✅ Set permissions
# ✅ Update .env file automatically
```

### Method 2: Manual SQL Script
```powershell
# Step 1: Edit passwords in the SQL file
notepad .\scripts\setup_postgresql.sql

# Step 2: Find and replace:
# CHANGE_THIS_ADMIN_PASSWORD_123 → your admin password
# CHANGE_THIS_APP_PASSWORD_456 → your app password
# CHANGE_THIS_READER_PASSWORD_789 → your reader password

# Step 3: Run the script
psql -U postgres -f .\scripts\setup_postgresql.sql
```

### Method 3: Interactive psql Commands
```powershell
# Step 1: Connect to PostgreSQL
psql -U postgres

# Step 2: Run commands from the guide
# See: docs/POSTGRESQL_SETUP_GUIDE.md
```

---

## 🔐 User Accounts Created

| Username | Password (change!) | Access Level | Use For |
|----------|-------------------|--------------|---------|
| `parking_admin` | CHANGE_THIS_ADMIN_PASSWORD_123 | Full access | Database maintenance |
| `parking_app` | CHANGE_THIS_APP_PASSWORD_456 | Read/Write | Backend API |
| `parking_reader` | CHANGE_THIS_READER_PASSWORD_789 | Read-only | Analytics |

---

## 📝 Update .env File

After setup, add this to your `.env` file:

```env
# PostgreSQL Database (use parking_app user for application)
DATABASE_URL=postgresql://parking_app:your-password-here@localhost:5432/parking_db
```

---

## ✅ Test Connection

### Test with psql:
```powershell
# Test application user
psql -U parking_app -d parking_db -h localhost

# If successful, you'll see:
# parking_db=>
```

### Test with Python:
```powershell
# Test connection from Python
python -c "import psycopg; conn = psycopg.connect('postgresql://parking_app:your-password@localhost:5432/parking_db'); print('✅ Connected!'); conn.close()"
```

### Run system test:
```powershell
# This will verify PostgreSQL connection
python test\general_tests\test_system_requirements.py
```

---

## 🔧 Common Commands

### Connect to database:
```powershell
psql -U parking_app -d parking_db
```

### List databases:
```sql
\l
```

### List tables:
```sql
\dt
```

### Describe table:
```sql
\d table_name
```

### List users:
```sql
\du
```

### Exit psql:
```sql
\q
```

---

## 🔑 Change Password Later

```sql
-- Connect as superuser
psql -U postgres

-- Change user password
ALTER USER parking_app WITH PASSWORD 'new_secure_password';

-- Verify
\du
```

Then update `.env` file with new password!

---

## 🐛 Troubleshooting

### Issue: "password authentication failed"

**Solution 1: Reset postgres password**
```powershell
# Connect to PostgreSQL (edit pg_hba.conf first - see guide)
psql -U postgres
```
```sql
ALTER USER postgres WITH PASSWORD 'new_password';
```

**Solution 2: Check pg_hba.conf**
```
Location: C:\Program Files\PostgreSQL\XX\data\pg_hba.conf

Change:
host    all    all    127.0.0.1/32    peer

To:
host    all    all    127.0.0.1/32    md5
```

### Issue: "database does not exist"
```sql
CREATE DATABASE parking_db;
```

### Issue: Service not running
```powershell
# Start service
net start postgresql-x64-XX

# Or use Services app
services.msc
```

---

## 📊 Check Setup Status

### Check PostgreSQL is running:
```powershell
Get-Service postgresql*
```

### Check database exists:
```powershell
psql -U postgres -c "\l" | Select-String "parking_db"
```

### Check users exist:
```powershell
psql -U postgres -c "\du" | Select-String "parking"
```

---

## 🎯 What Each User Can Do

### parking_admin (Full Access)
```sql
-- Can do EVERYTHING
CREATE TABLE ...
DROP TABLE ...
ALTER TABLE ...
SELECT, INSERT, UPDATE, DELETE
GRANT/REVOKE permissions
```

### parking_app (Read/Write)
```sql
-- Can do CRUD operations
SELECT * FROM parking_spaces;
INSERT INTO parking_spaces ...
UPDATE parking_spaces SET ...
DELETE FROM parking_spaces WHERE ...
CREATE TABLE ...  -- Can create tables
```

### parking_reader (Read-Only)
```sql
-- Can ONLY read
SELECT * FROM parking_spaces;  -- ✅ Works
INSERT INTO ...                -- ❌ Permission denied
UPDATE ...                     -- ❌ Permission denied
DELETE ...                     -- ❌ Permission denied
```

---

## 📁 Files Created

1. `docs/POSTGRESQL_SETUP_GUIDE.md` - Detailed step-by-step guide
2. `scripts/setup_postgresql.sql` - SQL setup script
3. `scripts/setup_postgresql.ps1` - Automated PowerShell script
4. `docs/POSTGRESQL_QUICK_REFERENCE.md` - This file!

---

## 🎉 Success Checklist

- [ ] PostgreSQL installed and running
- [ ] Database `parking_db` created
- [ ] Users created (parking_admin, parking_app, parking_reader)
- [ ] Permissions set correctly
- [ ] `.env` file updated with DATABASE_URL
- [ ] Connection test successful
- [ ] System requirements test passes

---

## 🔗 Connection String Format

```
postgresql://username:password@host:port/database

Example:
postgresql://parking_app:mypassword@localhost:5432/parking_db
         ↑          ↑           ↑        ↑          ↑
      username   password     host     port     database
```

---

## 📞 Need More Help?

See detailed guide: `docs/POSTGRESQL_SETUP_GUIDE.md`

Or run:
```powershell
Get-Help .\scripts\setup_postgresql.ps1
```

---

## ⚡ Quick Commands Summary

```powershell
# Setup (choose one)
.\scripts\setup_postgresql.ps1                    # Automated
psql -U postgres -f .\scripts\setup_postgresql.sql  # Manual

# Test
psql -U parking_app -d parking_db                 # Test connection
python test\general_tests\test_system_requirements.py  # Run tests

# Check status
Get-Service postgresql*                           # Check service
psql -U postgres -c "\l"                         # List databases
psql -U postgres -c "\du"                        # List users
```

---

That's it! Your PostgreSQL database should now be ready to use! 🚀
