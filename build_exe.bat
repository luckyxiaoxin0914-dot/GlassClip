@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [GlassClip] 正在安装 PyInstaller 并打包为独立 EXE...
python -m pip install pyinstaller -r requirements.txt
if errorlevel 1 (
    echo [错误] 安装 PyInstaller 失败。
    pause
    exit /b 1
)

python -m PyInstaller --noconfirm --windowed --onefile --icon "glassclip.ico" --name "GlassClip" main.py
if errorlevel 1 (
    echo [错误] 打包失败。
    pause
    exit /b 1
)

echo.
echo [完成] 独立程序已生成在 dist\GlassClip.exe，可直接双击运行并开启开机自启！
pause
