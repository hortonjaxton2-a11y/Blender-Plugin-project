@echo off
chcp 65001 >nul
set "PY=D:\Blender\blender-5.2.3-windows-x64\5.2\python\bin\python.exe"
if not exist "%PY%" (
  echo 未找到默认 Blender 捆绑 Python：%PY%
  echo 请改用：python plugin-v0.2\scripts\launch_demo.py --blender "你的blender.exe路径"
  pause
  exit /b 1
)
"%PY%" -B -X utf8 "%~dp0scripts\launch_demo.py" %*
pause
