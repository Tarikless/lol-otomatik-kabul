@echo off
REM Tek dosyalik LoLOtomatikKabul.exe olusturur (dist klasorunde).
python -m pip install --upgrade -r requirements.txt pyinstaller || goto :err
python -m PyInstaller --onefile --windowed --name LoLOtomatikKabul app.py || goto :err
echo.
echo Hazir: dist\LoLOtomatikKabul.exe
pause
exit /b 0
:err
echo Bir hata olustu. Python kurulu mu? https://www.python.org/downloads/ (kurarken "Add python.exe to PATH" isaretleyin)
pause
exit /b 1
