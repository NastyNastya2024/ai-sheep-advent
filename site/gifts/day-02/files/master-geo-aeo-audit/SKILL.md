---
name: master-geo-aeo-audit
description: "Проводит аудит сайта по Technical SEO, GEO, AEO, контенту и доверию. Используй, когда нужен общий отчёт по URL или папке сайта и список исправлений."
---

# Master GEO / AEO audit

## Порядок

1. Уточни адрес сайта или папку. Не выдумывай страницы, которых нет в ответе сервера.
2. Запусти `python3 audit.py` для этого адреса или папки и сохрани вывод.
3. По очереди примени навыки: `website-crawler-audit`, `technical-seo-audit`, `llm-crawler-optimizer`, `structured-data-optimizer`, `answer-first-content`, `geo-entity-optimization`, `ai-citation-optimizer`, `content-gap-analyzer`, `internal-linking-optimizer`, `authority-trust-audit`.
4. `geo-visibility-audit` и `ai-search-visibility-tracker` запускай только если пользователь дал доступ к ответам AI или Search Console. Иначе напиши «не измерено».
5. Собери отчёт по `report-template.md`.

## Правила отчёта

- Индексы 0–100 внутренние. Не называй их оценкой Google или ChatGPT.
- Раздели пункты: проверено автоматически; можно исправить в коде; нужен Search Console, GA4 или другой доступ; нельзя измерить без повторных проверок AI-ответов.
- Приоритеты: Critical блокирует индексацию, High мешает обнаружению, Medium улучшает структуру, Low — дополнительные правки.
- Исправления вноси только после явного согласия. Сначала покажи diff. Учитывай стек: HTML, WordPress, Webflow, Shopify, Next.js или React.
- Не обещай попадание в AI-ответы. Для Google основа — обычное SEO и полезный оригинальный контент. Отдельной Schema для AI Overviews нет. `llms.txt` Google Search не использует.
