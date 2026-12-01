@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo === Запуск Telegram-бота Butter Note («Нота Масла») ===
if not exist "config.json" (
  echo Файл config.json не найден!
  echo 1. Скопируйте config.example.json в config.json
  echo 2. Вставьте токен от @BotFather в поле bot_token
  pause
  exit /b 1
)
python bot.py
pause
