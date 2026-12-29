# Установка навыков GEO и SEO

Каждый навык — папка с файлом `SKILL.md`. Имя папки совпадает с полем `name`.

## Один проект

Распакуйте архив. В примере материалы лежат в `~/Downloads/day-02/files`.

```bash
SKILLS_SRC="$HOME/Downloads/day-02/files"
mkdir -p .claude/skills
for skill in master-geo-aeo-audit website-crawler-audit technical-seo-audit llm-crawler-optimizer structured-data-optimizer answer-first-content geo-entity-optimization ai-citation-optimizer content-gap-analyzer internal-linking-optimizer authority-trust-audit geo-visibility-audit ai-search-visibility-tracker; do
  cp -R "$SKILLS_SRC/$skill" .claude/skills/
done
```

Скрипт аудита и учебный сайт можно оставить рядом с проектом:

```bash
cp "$SKILLS_SRC/audit.py" .
cp -R "$SKILLS_SRC/practice-site" .
```

В Claude Code выполните `/skills`. Если нового навыка нет, выполните `/reload-skills`.

Для первой проверки вызовите навык вручную: `/master-geo-aeo-audit practice-site`.
