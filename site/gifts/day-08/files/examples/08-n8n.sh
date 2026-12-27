#!/usr/bin/env bash
# Запустите n8n и откройте http://localhost:5678
npx n8n@stable

# В редакторе создайте workflow:
# Manual Trigger -> Edit Fields (Set) -> HTTP Request
# В Edit Fields добавьте поле city со значением Moscow.
# В HTTP Request выполните GET-запрос:
# https://geocoding-api.open-meteo.com/v1/search?name=Moscow&count=1
# Запустите workflow и посмотрите координаты города.
