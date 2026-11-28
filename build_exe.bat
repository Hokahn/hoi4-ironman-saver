@echo off
rem Builds HOI4IronmanSaver.exe (needs Python 3.10+)
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller || goto :err
python IronmanSaver.pyw --test || goto :err
python -m PyInstaller --noconfirm --onefile --noconsole --name HOI4IronmanSaver --icon icon.ico IronmanSaver.pyw || goto :err
echo.
echo Fertig: dist\HOI4IronmanSaver.exe
pause
exit /b 0
:err
echo Fehler beim Bauen.
pause
exit /b 1
