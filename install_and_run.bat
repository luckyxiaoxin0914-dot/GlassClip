@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo   GlassClip 一键安装与启动向导
echo ============================================
echo.

set "PY_CMD="
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 --version >nul 2>&1
    if %errorlevel%==0 set "PY_CMD=py -3"
)

if not defined PY_CMD (
    where python >nul 2>&1
    if %errorlevel%==0 (
        python --version >nul 2>&1
        if %errorlevel%==0 set "PY_CMD=python"
    )
)

if not defined PY_CMD (
    echo [错误] 未在系统中检测到可用的 Python 3 环境！
    echo.
    echo 请先安装 Python 3.10 或更高版本：
    echo   https://www.python.org/downloads/windows/
    echo 安装时请务必勾选底部的 "Add python.exe to PATH"。
    echo.
    pause
    exit /b 1
)

echo [1/3] 检测到 Python:
%PY_CMD% --version
echo.

echo [2/3] 正在检查 / 安装依赖（PySide6、psutil）...
%PY_CMD% -c "import PySide6, psutil" >nul 2>&1
if not %errorlevel%==0 (
    %PY_CMD% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [提示] 默认源下载失败，正在尝试使用国内清华镜像源安装...
        %PY_CMD% -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
        if errorlevel 1 (
            echo.
            echo [错误] 依赖安装失败，请检查网络连接后重试。
            pause
            exit /b 1
        )
    )
) else (
    echo 依赖已就绪，跳过下载。
)
echo.

echo [3/3] 正在启动 GlassClip...
for /f "delims=" %%i in ('%PY_CMD% -c "import sys, pathlib; p=pathlib.Path(sys.executable); pw=p.with_name('pythonw.exe'); print(pw if pw.exists() else p)"') do set "PYW_EXE=%%i"

start "" "%PYW_EXE%" "%~dp0main.py"
echo.
echo [完成] 已触发启动！
echo 若桌面未弹出窗口，请双击同目录下的 debug_run.bat 查看具体报错信息。
timeout /t 3 >nul
exit /b 0
