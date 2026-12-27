# Установка Skills в Claude Code

## Что установить

Каждый навык — отдельная папка с файлом `SKILL.md`. Имя папки совпадает с полем `name`. Устанавливайте папку целиком и сохраняйте точное имя файла заглавными буквами.

## Установка в один проект

Подходит для командной работы: папку `.claude/skills` можно добавить в репозиторий.

1. Распакуйте скачанный архив. Если вы скачали отдельные файлы, разложите их по папкам с именами навыков.
2. Откройте терминал в корне своего проекта.
3. Укажите путь к папке, внутри которой лежат папки навыков. Например, если архив распакован в `~/Downloads/day-02`, проверьте расположение командой `ls`.

```bash
SKILLS_SRC="$HOME/Downloads/day-02"
ls "$SKILLS_SRC"
```

Если внутри есть вложенная папка `files`, добавьте её к пути: `SKILLS_SRC="$HOME/Downloads/day-02/files"`.

4. Скопируйте три навыка для практического задания:

```bash
mkdir -p .claude/skills
for skill in debugger test-writer documentation-writer; do
  if [ -e ".claude/skills/$skill" ]; then
    echo "Пропущено: .claude/skills/$skill уже существует"
  else
    cp -R "$SKILLS_SRC/$skill" .claude/skills/
  fi
done
```

Чтобы установить все десять навыков:

```bash
mkdir -p .claude/skills
for skill in frontend-designer code-reviewer debugger refactoring api-builder test-writer seo-specialist performance-auditor database-designer documentation-writer; do
  if [ -e ".claude/skills/$skill" ]; then
    echo "Пропущено: .claude/skills/$skill уже существует"
  else
    cp -R "$SKILLS_SRC/$skill" .claude/skills/
  fi
done
```

## Установка для всех проектов

Скопируйте нужные папки в домашний каталог:

```bash
mkdir -p ~/.claude/skills
cp -R "$SKILLS_SRC/debugger" ~/.claude/skills/
```

Перед копированием проверьте, нет ли там навыка с таким же именем. Если личный и проектный навыки называются одинаково, Claude Code использует личный.

## Windows PowerShell

```powershell
$SkillsSrc = "$HOME\Downloads\day-02"
New-Item -ItemType Directory -Force -Path ".claude\skills" | Out-Null
Copy-Item -Recurse -Path "$SkillsSrc\debugger" -Destination ".claude\skills\"
```

## Проверка

Запустите `claude` в корне проекта и выполните:

```text
/skills
```

Затем вызовите навык:

```text
/debugger Найди причину ошибки в pricing.py и исправь её.
```

Можно описать задачу обычными словами: «Напиши тесты для pricing.py». Claude выберет подходящий навык по его описанию.

## Если навык не работает

| Проблема | Решение |
| --- | --- |
| Навыка нет в `/skills` | Проверьте путь: правильный вариант — `.claude/skills/debugger/SKILL.md`. Частая ошибка — лишняя вложенная папка или имя `skill.md` |
| Навык только что скопирован | Выполните `/reload-skills` или перезапустите Claude Code |
| Claude не выбирает навык сам | Вызовите его вручную через `/debugger` или уточните описание в поле `description` |
| Запускается другая версия | Проверьте одноимённые папки в проекте и в `~/.claude/skills` |
| Навык нужен в облачной сессии | Добавьте проектную папку навыка в репозиторий: локальные личные навыки туда не передаются |

## Обновление и удаление

Перед обновлением сохраните свои изменения в навыке. Затем замените папку новой версией. Для удаления удалите только папку ненужного навыка из `.claude/skills` или `~/.claude/skills`.

Официальная документация: [Claude Code Skills](https://code.claude.com/docs/en/skills).
