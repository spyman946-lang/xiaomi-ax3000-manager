# Вспомогательные скрипты

Запускайте из корня репозитория:

```powershell
cd xiaomi-ax3000-manager
python scripts\generate_icon.py
python scripts\diagnose.py
python scripts\test_device_apis.py
```

| Скрипт | Назначение |
|--------|------------|
| `generate_icon.py` | Создать `assets/router.ico` и `router.png` (нужен Pillow) |
| `diagnose.py` | Пошаговая проверка входа и API роутера |
| `test_device_apis.py` | Read-only проверка endpoint устройств |

Перед `diagnose.py` и `test_device_apis.py` создайте `config.json` из `config.example.json`.
