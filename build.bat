@echo off
echo Building Record Extractor EXE...
pyinstaller --noconfirm --onedir --windowed --name "Record_Extractor" --icon "img/icon.ico" --collect-all torchvision --collect-all torch --collect-all easyocr --collect-data src --hidden-import torchvision --hidden-import torchvision.ops --copy-metadata torch --copy-metadata torchvision --copy-metadata easyocr main.py
echo Done! Output located at: dist\Record_Extractor
pause
