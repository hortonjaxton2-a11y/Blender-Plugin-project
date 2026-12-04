@echo off
cd /d "%~dp0.."
"D:\Blender\blender-5.2.3-windows-x64\5.2\python\bin\python.exe" "plugin\scripts\launch_demo.py"
if errorlevel 1 pause
