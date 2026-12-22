@echo off
setlocal
cd /d "%~dp0"
echo Building ToA-Translator-Studio.exe ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --windowed --name "ToA-Translator-Studio" --icon "assets\app_icon.ico" --add-data "assets\app_icon.ico;assets" --add-data "assets\github_icon.png;assets" --collect-all customtkinter --collect-all arabic_reshaper --collect-all bidi run.py
if errorlevel 1 (
    echo Build failed!
    exit /b 1
)
echo.
echo Build succeeded! Output: dist\ToA-Translator-Studio.exe
endlocal
