@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [GlassClip 调试模式] 将保留控制台窗口以显示详细日志...
echo.

set "PY_CMD="
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 --version >nul 2>&1
    if %errorlevel%==0 set "PY_CMD=py -3"
)
if not defined PY_CMD (
    where python >nul 2>&1
    if %errorlevel%==0 set "PY_CMD=python"
)

if not defined PY_CMD (
    echo [错误] 未检测到 Python，请先安装 Python 3.10+ 并勾选 Add Python to PATH。
    pause
    exit /b 1
)

%PY_CMD% "%~dp0main.py"
echo.
echo [程序已退出，退出码: %errorlevel%]
pause
