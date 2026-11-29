#!/bin/bash
set -e

echo "=================================================="
echo " Building Standalone SwasthyaConnect (macOS)"
echo "=================================================="

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

source .venv/bin/activate

echo "Installing PyInstaller if needed..."
python -m pip install --quiet pyinstaller

echo "Running PyInstaller..."
pyinstaller --noconfirm --clean SwasthyaConnect.spec

echo ""
echo "✅ Build Complete!"
echo "   • macOS App Bundle : dist/SwasthyaConnect.app"
echo "   • Standalone Binary: dist/SwasthyaConnect/SwasthyaConnect"
echo ""
echo "Note: First launch seeds ~/SwasthyaConnectData/swasthya_v1.db automatically."

