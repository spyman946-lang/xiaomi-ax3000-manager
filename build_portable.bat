@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo  Сборка переносной версии Xiaomi AX3000
echo ========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo Ошибка: не найден Python. Установите Python 3.10+ с python.org
    pause
    exit /b 1
)

echo [1/3] Установка зависимостей...
python -m pip install -r requirements-build.txt -q
if errorlevel 1 (
    echo Ошибка установки пакетов.
    pause
    exit /b 1
)

echo [1b] Иконка роутера...
if not exist "assets\router.ico" (
    python scripts\generate_icon.py
    if errorlevel 1 (
        echo Предупреждение: иконка не создана. pip install Pillow
    )
)

echo [2/3] Сборка exe (1-3 минуты)...
python -m PyInstaller --noconfirm --clean xiaomi-ax3000.spec
if errorlevel 1 (
    echo Ошибка сборки.
    pause
    exit /b 1
)

set OUT=dist\XiaomiAX3000
echo [3/3] Подготовка папки...
if not exist "%OUT%" (
    echo Папка %OUT% не найдена.
    pause
    exit /b 1
)

copy /Y config.example.json "%OUT%\config.example.json" >nul
if not exist "%OUT%\config.json" copy /Y config.example.json "%OUT%\config.json" >nul
copy /Y reset_settings.bat "%OUT%\reset_settings.bat" >nul
copy /Y reset_config.ps1 "%OUT%\reset_config.ps1" >nul
copy /Y reset_config.py "%OUT%\reset_config.py" >nul 2>nul
if exist "assets\router.ico" (
    if not exist "%OUT%\assets" mkdir "%OUT%\assets"
    copy /Y assets\router.ico "%OUT%\assets\" >nul
    copy /Y assets\router.png "%OUT%\assets\" >nul
)

(
echo @echo off
echo chcp 65001 ^>nul
echo cd /d "%%~dp0"
echo start "" "XiaomiAX3000.exe"
) > "%OUT%\Запуск.bat"

copy /Y portable\README_portable.txt "%OUT%\Прочти_меня.txt" >nul 2>&1

echo.
echo ========================================
echo  Готово: %OUT%
echo  Скопируйте всю папку XiaomiAX3000 на флешку.
echo  Запуск: Запуск.bat или XiaomiAX3000.exe
echo ========================================
echo.
pause
