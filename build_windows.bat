@echo off
echo ==================================================
echo  Building Standalone SwasthyaConnect.exe (Windows)
echo ==================================================

if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo Installing dependencies and PyInstaller...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo Running PyInstaller (Single-File EXE)...
set PYINSTALLER_ONEFILE=1
pyinstaller --noconfirm --clean SwasthyaConnect.spec

echo.
echo Build Complete!
echo   Standalone Executable: dist\SwasthyaConnect.exe
echo Copy dist\SwasthyaConnect.exe to any Windows PC to run.
pause

