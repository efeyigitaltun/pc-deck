@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE="
if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
) else (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE (
    echo [HATA] Python bulunamadi. Python 3.11+ kurun veya .venv olusturun.
    pause
    exit /b 1
)

set "LOCAL_IP="
for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "$ip = Get-NetIPConfiguration -ErrorAction SilentlyContinue ^| Where-Object { $_.IPv4DefaultGateway } ^| Select-Object -First 1 -ExpandProperty IPv4Address ^| Select-Object -First 1 -ExpandProperty IPAddress; if (-not $ip) { $ip = Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred -ErrorAction SilentlyContinue ^| Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } ^| Select-Object -First 1 -ExpandProperty IPAddress }; if ($ip) { $ip }" 2^>nul`) do set "LOCAL_IP=%%I"

if defined LOCAL_IP (
    echo Wi-Fi URL: http://%LOCAL_IP%:8000
) else (
    echo [UYARI] Etkin yerel IPv4 adresi bulunamadi.
)

call :setup_adb

echo.
echo PC Kontrol Merkezi baslatiliyor...
"%PYTHON_EXE%" -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" echo [HATA] Sunucu %EXIT_CODE% hata koduyla kapandi.
pause
exit /b %EXIT_CODE%

:setup_adb
where adb >nul 2>&1 || exit /b 0
set "ADB_SERIAL="
for /f "skip=1 tokens=1,2" %%A in ('adb devices 2^>nul') do (
    if "%%B"=="device" if not defined ADB_SERIAL set "ADB_SERIAL=%%A"
)
if not defined ADB_SERIAL exit /b 0
adb -s "%ADB_SERIAL%" reverse tcp:8000 tcp:8000 >nul 2>&1
if not errorlevel 1 echo USB-C URL: http://127.0.0.1:8000
exit /b 0
