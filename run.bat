@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo   Social Scraper | USB Portable Launcher
echo ==========================================
echo.

:: Check for browser
where brave >nul 2>&1
if %errorlevel% neq 0 (
    where chrome >nul 2>&1
    if %errorlevel% neq 0 (
        echo [WARNING] No Brave or Chrome found. Manual login may be required.
    )
)

:: Install requirements
if exist "requirements.txt" (
    echo [INFO] Verifying dependencies...
    pip install -r requirements.txt --quiet
)

:: Run the app
echo [INFO] Starting Flask server...
echo [INFO] Application will be available at http://127.0.0.1:5000
echo.
start "" "http://127.0.0.1:5000"
python app.py

pause
