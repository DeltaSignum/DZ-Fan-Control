@echo off
setlocal
cd /d "%~dp0"
py -3 -m unittest -v || exit /b 1
py -3 -m PyInstaller --clean --noconfirm --onefile --windowed --name DS_Fan_Control_2_1 --icon=fan.ico --add-data "fan.ico;." FAN_CONTROL_V2.py || exit /b 1
echo Built dist\DS_Fan_Control_2_1.exe
