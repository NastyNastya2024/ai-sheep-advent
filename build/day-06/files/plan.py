#!/usr/bin/env python3
"""Проверяет план подключения API и печатает маршруты задач."""

import json
import sys
from pathlib import Path

TASKS = {
    "text": "Текст",
    "vision": "Анализ изображений",
    "image": "Генерация изображений",
    "video": "Генерация видео",
    "audio": "Речь и аудио",
}
PLATFORMS = {
    "OpenRouter",
    "Google AI Studio",
    "Replicate",
    "fal.ai",
    "Groq",
}
CHECKS = {
    "free_tier_limits": "лимиты бесплатного тарифа",
    "commercial_use": "коммерческое использование",
    "data_storage": "хранение данных",
    "model_license": "лицензия модели",
}


def load(path):
    return json.loads(Path(path).read_text())


def validate(plan):
    errors = []
    if not str(plan.get("product", "")).strip():
        errors.append("Укажите название продукта в поле product.")
    routes = plan.get("routes") or {}
    for key, title in TASKS.items():
        route = routes.get(key) or {}
        primary = route.get("primary")
        fallback = route.get("fallback")
        if primary not in PLATFORMS:
            errors.append(f"{title}: основной API должен быть одной из пяти платформ.")
        if fallback not in PLATFORMS:
            errors.append(f"{title}: резервный API должен быть одной из пяти платформ.")
        if primary and primary == fallback:
            errors.append(f"{title}: резерв должен отличаться от основного API.")
    checks = plan.get("checks") or {}
    missing = [label for key, label in CHECKS.items() if checks.get(key) is not True]
    return errors, missing


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "sample-plan.json"
    plan = load(path)
    errors, missing = validate(plan)
    if errors:
        print("План пока нельзя использовать:")
        for error in errors:
            print("-", error)
        return 1

    print("Продукт:", plan["product"])
    print("Платные пользователи:", "да" if plan.get("paid_users") else "нет")
    print()
    print("Маршруты:")
    for key, title in TASKS.items():
        route = plan["routes"][key]
        print(f"- {title}: {route['primary']}, резерв {route['fallback']}")
    print()
    if missing:
        print("Перед платным запуском ещё проверьте:")
        for item in missing:
            print("-", item)
        return 2

    print("Чек-лист закрыт. Бесплатный тариф всё равно перепроверьте на сайте платформы.")
    if plan.get("paid_users"):
        print("Для платного продукта бесплатная квота сама по себе не является разрешением на коммерческое использование.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
