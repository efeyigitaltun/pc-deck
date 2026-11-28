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
    echo [HATA] Python bulunamadi. Derleme icin Python 3.11+ gereklidir.
    pause
    exit /b 1
)

echo Paketleme bagimliliklari kuruluyor...
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 goto :failed

echo PCKontrolMerkezi.exe olusturuluyor...
"%PYTHON_EXE%" -m PyInstaller --noconfirm --clean pc_kontrol.spec
if errorlevel 1 goto :failed

echo.
echo Basarili: dist\PCKontrolMerkezi.exe
pause
exit /b 0

:failed
echo.
echo [HATA] Paketleme tamamlanamadi.
pause
exit /b 1
