@echo off
rem Builds HOI4SavegameManager.exe (needs Python 3.10+)
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller || goto :err
python SavegameManager.pyw --test || goto :err
python -m PyInstaller --noconfirm --onefile --noconsole --name HOI4SavegameManager --icon icon.ico SavegameManager.pyw || goto :err
echo.
echo Fertig: dist\HOI4SavegameManager.exe
pause
exit /b 0
:err
echo Fehler beim Bauen.
pause
exit /b 1
