#!/usr/bin/env python3
"""Два запроса к Claude API с одинаковым кешируемым началом.

Запуск: python3 cached_request.py
Проверка без сети: python3 cached_request.py --dry-run
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def build_request(model, system, question):
    return {
        "model": model,
        "max_tokens": 1024,
        "system": [
            {
                "type": "text",
                "text": system,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        "messages": [{"role": "user", "content": question}],
    }


def send(payload, api_key):
    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2026-10-21",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Показать запрос без отправки")
    parser.add_argument(
        "--system-file",
        type=Path,
        default=Path(__file__).with_name("system.txt"),
        help="Файл с постоянной инструкцией",
    )
    args = parser.parse_args()

    try:
        system = args.system_file.read_text(encoding="utf-8")
    except OSError as error:
        print(f"Не удалось прочитать инструкцию: {error}", file=sys.stderr)
        return 1

    model = os.environ.get("ANTHROPIC_MODEL", "")
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not args.dry_run and (not model or not api_key):
        print("Задайте переменные окружения ANTHROPIC_API_KEY и ANTHROPIC_MODEL.", file=sys.stderr)
        return 1

    questions = [
        "Как оформить заголовок статьи? Ответь одним предложением.",
        "Как оформить список источников? Ответь одним предложением.",
    ]
    for number, question in enumerate(questions, 1):
        payload = build_request(model or "[идентификатор модели]", system, question)
        if args.dry_run:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            continue
        try:
            result = send(payload, api_key)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            print(f"Ошибка API {error.code}: {detail}", file=sys.stderr)
            return 1
        except urllib.error.URLError as error:
            print(f"Ошибка соединения: {error.reason}", file=sys.stderr)
            return 1

        print(f"Запрос {number}")
        for block in result.get("content", []):
            if block.get("type") == "text":
                print(block["text"])
        print(json.dumps(result.get("usage", {}), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
