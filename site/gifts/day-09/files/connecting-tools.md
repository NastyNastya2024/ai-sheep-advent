# Подключение модели и инструментов

## 1. Подготовка

Нужен Python 3.10 или новее. Устанавливать сторонние пакеты не требуется. Сохраните все файлы набора в одну папку и откройте в ней терминал.

```bash
python3 --version
python3 research_agent.py "AI-агент" --mode demo
```

В Windows используйте команду `py` вместо `python3`. Команды `export` ниже предназначены для macOS и Linux. В Windows PowerShell задайте переменную так:

```powershell
$env:LLM_MODEL = "название-модели"
```

## 2. Режимы

| Режим | Поиск | Анализ | Что требуется |
| --- | --- | --- | --- |
| `demo` | Локальный `demo-sources.json` | Извлечение цитат | Только Python |
| `web` | Википедия или Tavily | Извлечение цитат | Интернет |
| `live` | Википедия или Tavily | Языковая модель | Интернет и настроенная модель |

## 3. Подключение языковой модели

Агент использует API Chat Completions, совместимый с OpenAI: `POST /chat/completions`.

```bash
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_MODEL="[идентификатор модели из кабинета провайдера]"
read -s LLM_API_KEY
export LLM_API_KEY
python3 research_agent.py "Солнечные панели" --mode live
```

После `read -s` вставьте ключ и нажмите Enter: символы не будут отображаться. Замените значение `LLM_MODEL` на идентификатор доступной вам модели. Можно также задать `OPENAI_API_KEY`; переменная `LLM_API_KEY` имеет приоритет.

Для локальной модели установите Ollama, загрузите модель и запустите сервер. Пример:

```bash
ollama pull gpt-oss:20b
ollama serve
```

Если Ollama уже запущена как приложение, отдельная команда `ollama serve` не нужна. В другом терминале в папке набора выполните:

```bash
unset LLM_API_KEY OPENAI_API_KEY
export LLM_BASE_URL="http://localhost:11434/v1"
export LLM_MODEL="gpt-oss:20b"
python3 research_agent.py "Солнечные панели" --mode live
```

Модель должна устойчиво возвращать JSON. Если локальная модель слишком требовательна к ресурсам, выберите меньшую модель с поддержкой русского языка.

## 4. Поиск в Википедии

Википедия используется по умолчанию и не требует ключа.

```bash
python3 research_agent.py "Удалённая работа" --mode web
python3 research_agent.py "Solar panel" --mode web --lang en
```

Инструмент `search` отправляет запрос к MediaWiki API и получает названия и идентификаторы статей. Инструмент `read` загружает текст статьи по её идентификатору. Агент читает только те адреса, которые сам нашёл при поиске.

## 5. Поиск по всему интернету через Tavily

Создайте ключ в кабинете Tavily и выполните:

```bash
read -s TAVILY_API_KEY
export TAVILY_API_KEY
python3 research_agent.py "Солнечные панели" --mode live --search tavily
```

Tavily возвращает ссылки, фрагменты и, если доступно, содержимое страниц. Если полного текста нет, агент использует поисковый фрагмент. Перед массовыми запусками проверьте тарифы и лимиты сервиса.

## 6. Добавление собственного инструмента

Инструмент — это функция с описанием и строгим списком аргументов. Пример ниже добавляет чтение локальных заметок. Создайте файл `custom_agent.py` рядом с остальными файлами:

```python
from pathlib import Path
from agent_template import Tool, ToolError, Memory
from research_agent import ResearchAgent, Sources

NOTES = Path(__file__).resolve().parent / "notes"


def search_notes(query: str) -> list[dict]:
    NOTES.mkdir(exist_ok=True)
    found = []
    for path in sorted(NOTES.glob("*.txt")):
        if path.is_symlink():
            continue
        text = path.read_text(encoding="utf-8")[:6000]
        if query.lower() in text.lower():
            found.append({"file": path.name, "text": text})
    return found


class NotesAgent(ResearchAgent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tools["notes"] = Tool(
            name="notes",
            description="Поиск по локальным текстовым заметкам",
            parameters={"query": str},
            handler=search_notes,
        )

    def task_planner(self, task):
        return [{"action": "notes", "query": task}] + super().task_planner(task)

    def tool_selection(self, step):
        if step["action"] == "notes":
            return "notes", {"query": step["query"]}
        return super().tool_selection(step)

    def result_analysis(self, step, result):
        if step["action"] != "notes":
            return super().result_analysis(step, result)
        for item in result:
            if len(self.discovered) >= self.max_sources:
                break
            # Локальной заметке присваивается условный адрес для цитирования.
            from urllib.parse import quote
            url = "https://local.invalid/notes/" + quote(item["file"])
            sid = f"S{len(self.discovered) + 1}"
            source = {"title": "Локальная заметка: " + item["file"], "url": url}
            self.discovered[url] = {"id": sid, **source}
            self.read_sources[sid] = {"id": sid, **source, "content": item["text"]}


if __name__ == "__main__":
    agent = NotesAgent(Sources("demo"), Memory(None))
    print(agent.run("AI-агент"))
```

Создайте папку `notes` и файл `notes/agent.txt` с текстом: «AI-агент выполняет задачи пользователя и использует разрешённые инструменты.» Запустите `python3 custom_agent.py`.

Чтобы подключить внешний сервис, замените тело функции на HTTP-запрос. Храните ключ сервиса в переменной окружения, ограничьте время ожидания и возвращайте данные предсказуемой структуры. Для первого подключения давайте агенту только права на чтение.

## 7. Вариант без программирования: n8n

1. Создайте workflow и добавьте **Chat Trigger**.
2. Добавьте узел **AI Agent**. В качестве запроса пользователя передайте сообщение из чата.
3. В системное сообщение узла вставьте содержимое `system-prompt.txt`. Удалите из него требование возвращать JSON на промежуточных этапах: в n8n агент может сразу подготовить текстовый отчёт.
4. Подключите к **Chat Model** языковую модель с поддержкой вызова инструментов.
5. Подключите к **Tool** поисковый инструмент, например Wikipedia или HTTP Request Tool для Tavily.
6. При необходимости подключите **Simple Memory** к разъёму памяти.
7. В настройках AI Agent задайте **Max Iterations**, например 8.
8. Отправьте тему в чат и проверьте в журнале выполнения, какие инструменты вызвал агент.

В n8n итоговый текст формирует модель, поэтому проверяйте ссылки вручную. Python-версия дополнительно сверяет каждую цитату с прочитанным источником.

## 8. Если что-то не работает

| Симптом | Что проверить |
| --- | --- |
| `Укажите модель...` | Задана ли `LLM_MODEL` в текущем терминале |
| HTTP 401 или 403 | Ключ, права доступа и выбранный провайдер |
| HTTP 404 | `LLM_BASE_URL`: обычно адрес заканчивается на `/v1`; также проверьте название модели |
| HTTP 429 | Лимиты запросов и баланс провайдера |
| Ошибка сертификата на macOS | Установите сертификаты для вашей сборки Python или используйте системно настроенный Python |
| Демо не находит тему | Используйте одну из демо-тем или запустите `web` либо `live` |
