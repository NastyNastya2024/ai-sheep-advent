#!/usr/bin/env bash
ollama run gemma4 "Объясни в трёх предложениях, что такое векторная база данных"

# Тот же локальный сервер через HTTP API
curl http://localhost:11434/api/chat -d '{
  "model": "gemma4",
  "messages": [{"role": "user", "content": "Привет! Что ты умеешь?"}],
  "stream": false
}'
