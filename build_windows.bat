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

echo Running PyInstaller...
pyinstaller --noconfirm --clean SwasthyaConnect.spec

echo.
echo Build Complete!
echo   Standalone Folder: dist\SwasthyaConnect\SwasthyaConnect.exe
echo Copy the entire dist\SwasthyaConnect\ folder to any Windows PC to run.
pause

