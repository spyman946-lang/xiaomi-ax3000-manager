@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0"

title Xiaomi AX3000 — сброс настроек

echo.
echo  ============================================
echo   Xiaomi AX3000 Manager — сброс настроек
echo  ============================================
echo.
echo  Будет удалён сохранённый пароль, избранное
echo  и прочие параметры из config.json.
echo  Адрес роутера: http://192.168.100.1
echo.

set /p CONFIRM=  Продолжить? (Y/N): 
if /I not "%CONFIRM%"=="Y" (
    echo.
    echo  Отменено.
    goto :done
)

where python >nul 2>&1
if not errorlevel 1 (
    python "%~dp0reset_config.py" --yes
    if not errorlevel 1 goto :ok
    echo.
    echo  Python: ошибка, пробую PowerShell...
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0reset_config.ps1"
if errorlevel 1 (
    echo.
    echo  [Ошибка] Сброс не выполнен.
    goto :done
)

:ok
echo.
echo  Настройки сброшены. Запустите программу и введите пароль снова.

:done
echo.
pause
endlocal
