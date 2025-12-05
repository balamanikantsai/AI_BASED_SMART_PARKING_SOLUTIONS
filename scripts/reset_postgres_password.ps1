# Automated PostgreSQL Password Reset Script
# WARNING: This temporarily disables password authentication
'''
reset_postgres_password_guide.ps1: A PowerShell script that provides a 
step-by-step guide on how to reset the PostgreSQL database password.
'''
Write-Host "Starting password reset process..." -ForegroundColor Yellow

$pgService = "postgresql-x64-17"
$pgDataPath = "C:\Program Files\PostgreSQL\17\data"
$pgHbaFile = Join-Path $pgDataPath "pg_hba.conf"
$pgHbaBackup = Join-Path $pgDataPath "pg_hba.conf.backup"
$psqlPath = "C:\Program Files\PostgreSQL\17\bin\psql.exe"

# Check if running as Administrator
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "This script requires Administrator privileges!" -ForegroundColor Red
    Write-Host "Please run PowerShell as Administrator and try again." -ForegroundColor Yellow
    exit 1
}

try {
    # Step 1: Stop PostgreSQL
    Write-Host "1. Stopping PostgreSQL service..." -ForegroundColor Cyan
    Stop-Service $pgService -Force
    Start-Sleep -Seconds 2
    Write-Host "   Service stopped" -ForegroundColor Green

    # Step 2: Backup pg_hba.conf
    Write-Host "2. Backing up pg_hba.conf..." -ForegroundColor Cyan
    Copy-Item $pgHbaFile $pgHbaBackup -Force
    Write-Host "   Backup created: $pgHbaBackup" -ForegroundColor Green

    # Step 3: Modify pg_hba.conf
    Write-Host "3. Modifying pg_hba.conf to trust mode..." -ForegroundColor Cyan
    $content = Get-Content $pgHbaFile
    $content = $content -replace 'host\s+all\s+all\s+127\.0\.0\.1/32\s+scram-sha-256', 'host    all             all             127.0.0.1/32            trust'
    $content = $content -replace 'host\s+all\s+all\s+::1/128\s+scram-sha-256', 'host    all             all             ::1/128                 trust'
    $content | Set-Content $pgHbaFile
    Write-Host "   pg_hba.conf modified" -ForegroundColor Green

    # Step 4: Start PostgreSQL
    Write-Host "4. Starting PostgreSQL service..." -ForegroundColor Cyan
    Start-Service $pgService
    Start-Sleep -Seconds 3
    Write-Host "   Service started" -ForegroundColor Green

    # Step 5: Get new password
    Write-Host ""
    Write-Host "5. Enter new password for 'postgres' user:" -ForegroundColor Cyan
    $newPassword = Read-Host "New password" -AsSecureString
    $newPasswordText = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
        [Runtime.InteropServices.Marshal]::SecureStringToBSTR($newPassword))

    # Step 6: Reset password
    Write-Host "6. Resetting password..." -ForegroundColor Cyan
    $sql = "ALTER USER postgres WITH PASSWORD '$newPasswordText';"
    $env:PGPASSWORD = ""
    & $psqlPath -U postgres -h localhost -c $sql
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "   Password reset successful!" -ForegroundColor Green
    } else {
        Write-Host "   Password reset failed!" -ForegroundColor Red
        throw "Failed to reset password"
    }

    # Step 7: Restore pg_hba.conf
    Write-Host "7. Restoring pg_hba.conf..." -ForegroundColor Cyan
    Copy-Item $pgHbaBackup $pgHbaFile -Force
    Write-Host "   pg_hba.conf restored" -ForegroundColor Green

    # Step 8: Restart PostgreSQL
    Write-Host "8. Restarting PostgreSQL service..." -ForegroundColor Cyan
    Restart-Service $pgService
    Start-Sleep -Seconds 3
    Write-Host "   Service restarted" -ForegroundColor Green

    Write-Host ""
    Write-Host "============================================" -ForegroundColor Green
    Write-Host "Password reset complete!" -ForegroundColor Green
    Write-Host "============================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "New password: $newPasswordText" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Save this password securely!" -ForegroundColor Yellow
    Write-Host ""
    
} catch {
    Write-Host ""
    Write-Host "Error occurred: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Attempting to restore pg_hba.conf..." -ForegroundColor Yellow
    
    if (Test-Path $pgHbaBackup) {
        Copy-Item $pgHbaBackup $pgHbaFile -Force
        Write-Host "pg_hba.conf restored from backup" -ForegroundColor Green
    }
    
    Write-Host "Restarting PostgreSQL service..." -ForegroundColor Yellow
    Start-Service $pgService -ErrorAction SilentlyContinue
    
    exit 1
}
