#!/usr/bin/env bash
# Сначала загрузите локальную модель
ollama pull gemma4

# Затем запустите Open WebUI
DATA_DIR=~/.open-webui uvx --python 3.12 open-webui@latest serve

# Откройте http://localhost:8080
# Создайте первого пользователя — он станет администратором.
# Выберите gemma4 и отправьте вопрос в чат.
