# Каталог из 10 MCP для Claude Code

Команды подключения выполняются в обычном терминале (macOS или Linux, Bash/Zsh) из корня проекта. Проверочные запросы отправляются внутри Claude Code. По умолчанию сервер подключается только для вас и только в текущем проекте (`--scope local`).

Версии пакетов зафиксированы по состоянию на 27 декабря 2026 года. Перед обновлением прочитайте список изменений в репозитории. Если команда глобально установленного пакета не найдена, проверьте каталог глобальных npm-пакетов или выполните `uv tool update-shell` и откройте новый терминал.

## 1. GitHub — репозитории, issues и PR

**1. Репозиторий:** [github/github-mcp-server](https://github.com/github/github-mcp-server)

**2. Какие задачи решает.** Читать код и README удалённого репозитория, разбирать issues, просматривать изменения в pull request и сопоставлять их с локальным проектом.

**3. Установка.** Для удалённого сервера GitHub отдельная установка не нужна. Создайте [fine-grained personal access token](https://github.com/settings/personal-access-tokens/new) с коротким сроком действия: выберите только нужный репозиторий и права чтения Contents, Issues, Pull requests и Metadata. Введите токен в терминале без отображения на экране:

```bash
read -rs GITHUB_PAT
export GITHUB_PAT
```

Введите или вставьте токен и нажмите Enter.

**4. Подключение к Claude Code.**

```bash
claude mcp add-json github '{"type":"http","url":"https://api.githubcopilot.com/mcp/readonly","headers":{"Authorization":"Bearer ${GITHUB_PAT}","X-MCP-Toolsets":"repos,issues,pull_requests"}}'
```

**5. Проверка в Claude Code.**

```text
Через GitHub MCP покажи README и пять последних открытых issues репозитория [владелец/репозиторий].
```

**Безопасность и особенности.** Адрес `/readonly` отключает инструменты записи. Одинарные кавычки сохраняют ссылку `${GITHUB_PAT}` в конфигурации, поэтому сам токен туда не записывается. Задавайте переменную в том же терминале, из которого запускаете Claude Code. Исправления в практике вносятся в локальную копию проекта.

Локальный вариант через Docker без предварительного создания токена (при первом обращении откроется вход через браузер):

```bash
docker pull ghcr.io/github/github-mcp-server
claude mcp add github -e GITHUB_OAUTH_CALLBACK_PORT=8085 --transport stdio -- docker run -i --rm -p 127.0.0.1:8085:8085 -e GITHUB_OAUTH_CALLBACK_PORT -e GITHUB_READ_ONLY=1 ghcr.io/github/github-mcp-server
```

Выберите только один способ подключения. В локальном варианте права OAuth зависят от доступа вашей учётной записи; переменная `GITHUB_READ_ONLY=1` ограничивает сам MCP-сервер.

## 2. Filesystem — работа с файлами

**1. Репозиторий:** [modelcontextprotocol/servers/src/filesystem](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem)

**2. Какие задачи решает.** Читать, искать и перечислять файлы в заданной папке: например, в соседнем каталоге с документацией или общим модулем. Для основного проекта Claude Code уже имеет встроенные инструменты работы с файлами.

**3. Установка.** Нужен Node.js 24 или новее.

```bash
npm install -g @modelcontextprotocol/server-filesystem@2.6.0
```

**4. Подключение к Claude Code.**

Перейдите в папку, доступ к которой хотите разрешить, и выполните:

```bash
claude mcp add filesystem -- mcp-server-filesystem --read-only "$PWD"
```

**5. Проверка в Claude Code.**

```text
Через Filesystem MCP покажи список разрешённых каталогов и найди в них файлы с расширением .md.
```

**Безопасность и особенности.** Флаг `--read-only` оставляет только чтение. Указывайте конкретную папку проекта или документации. Если внутри неё лежат `.env` и ключи, сервер тоже сможет их прочитать, поэтому заранее вынесите секреты или выберите отдельный каталог без них.

## 3. PostgreSQL — запросы к базе данных

**1. Репозиторий:** [crystaldba/postgres-mcp](https://github.com/crystaldba/postgres-mcp)

**2. Какие задачи решает.** Изучать схему базы, выполнять SQL-запросы, смотреть планы выполнения и искать причины медленной работы. Используется Postgres MCP Pro от Crystal DBA: старый эталонный сервер `@modelcontextprotocol/server-postgres` архивирован.

**3. Установка.** Нужен `uv`. Команда ниже установит сервер в отдельное окружение с Python 3.12:

```bash
uv tool install --python 3.12 postgres-mcp==0.4.0
```

Подключитесь к локальной базе под администратором через `psql` и создайте отдельного пользователя. Команда `\password` запросит пароль.

```sql
CREATE ROLE mcp_reader LOGIN;
\password mcp_reader
GRANT CONNECT ON DATABASE myapp TO mcp_reader;
-- Подключитесь к базе myapp и выполните:
GRANT USAGE ON SCHEMA public TO mcp_reader;
GRANT SELECT ON public.products, public.orders TO mcp_reader;
ALTER ROLE mcp_reader SET default_transaction_read_only = on;
```

Замените имя базы и таблиц на свои. Затем введите строку подключения вида `postgresql://mcp_reader:[пароль]@localhost:5432/myapp`. Спецсимволы в пароле нужно закодировать для URL.

```bash
read -rs DATABASE_URI
export DATABASE_URI
```

**4. Подключение к Claude Code.**

```bash
claude mcp add-json postgres '{"command":"uvx","args":["--python","3.12","postgres-mcp==0.4.0","--access-mode=restricted"],"env":{"DATABASE_URI":"${DATABASE_URI}"}}'
```

**5. Проверка в Claude Code.**

```text
Через PostgreSQL MCP покажи список таблиц схемы public и структуру таблицы products.
```

**Безопасность и особенности.** Режим `--access-mode=restricted` выполняет запросы в транзакциях только для чтения. Права пользователя базы дают дополнительную защиту. Начинайте с локальной или тестовой базы без персональных данных.

## 4. Playwright — браузер и тестирование

**1. Репозиторий:** [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp)

**2. Какие задачи решает.** Открывать страницы, нажимать кнопки, заполнять формы, менять размер окна, читать сообщения консоли и делать снимки экрана. Подходит для воспроизведения ошибки и проверки исправления.

**3. Установка.** Нужны Node.js 20 или новее и браузер Google Chrome.

```bash
npm install -g @playwright/mcp@0.0.88
```

**4. Подключение к Claude Code.**

```bash
claude mcp add playwright -- mcp-server-playwright --isolated
```

**5. Проверка в Claude Code.**

```text
Через Playwright MCP открой https://example.com, сообщи заголовок страницы и сделай снимок экрана.
```

**Безопасность и особенности.** Параметр `--isolated` хранит профиль браузера в памяти. Используйте тестовые учётные записи. Для постоянных регрессионных тестов попросите Claude Code сохранить сценарий как тест `@playwright/test`: интерактивная проверка через MCP сама по себе не создаёт такой тест.

## 5. Context7 — актуальная документация

**1. Репозиторий:** [upstash/context7](https://github.com/upstash/context7)

**2. Какие задачи решает.** Находить документацию библиотек и примеры кода для конкретной версии. Помогает избежать устаревших API при исправлении ошибок и обновлении зависимостей.

**3. Установка.** Для удалённого сервера установка не требуется. Базовый доступ работает без ключа с ограничениями по числу запросов. Для повышенных лимитов можно получить ключ на [context7.com/dashboard](https://context7.com/dashboard).

**4. Подключение к Claude Code.**

```bash
claude mcp add --transport http context7 https://mcp.context7.com/mcp
```

**5. Проверка в Claude Code.**

```text
Через Context7 найди документацию React по хуку useEffect для версии React из package.json и приведи короткий пример очистки подписки.
```

**Безопасность и особенности.** Передавайте в запросах названия библиотек и общие вопросы, без секретов и закрытого кода. Если сервер сообщит о лимите, задайте `CONTEXT7_API_KEY`, удалите прежнее подключение командой `claude mcp remove context7` и выполните команду ниже.

```bash
read -rs CONTEXT7_API_KEY
export CONTEXT7_API_KEY
claude mcp add-json context7 '{"type":"http","url":"https://mcp.context7.com/mcp","headers":{"Authorization":"Bearer ${CONTEXT7_API_KEY}"}}'
```

## 6. Figma — контекст дизайна

**1. Репозиторий:** [figma/mcp-server-guide](https://github.com/figma/mcp-server-guide)

**2. Какие задачи решает.** Получать структуру макета, компоненты, переменные, стили и снимки выбранных фреймов, чтобы перенести дизайн в код с использованием компонентов проекта.

**3. Установка.** Нужен аккаунт Figma и доступ к файлу. Установите официальный плагин, который включает MCP-сервер и навыки работы с дизайном:

```bash
claude plugin install figma@claude-plugins-official
```

**4. Подключение к Claude Code.**

Запустите `claude`, введите `/mcp`, выберите Figma и пройдите авторизацию. Если предпочитаете ручное подключение без плагина, выполните вместо установки плагина:

```bash
claude mcp add --transport http figma https://mcp.figma.com/mcp
claude mcp login figma
```

**5. Проверка в Claude Code.**

```text
Через Figma MCP получи контекст дизайна и переменные фрейма [ссылка на фрейм Figma]. Перечисли основные блоки, ничего не меняя в Figma.
```

**Безопасность и особенности.** Скопируйте в Figma ссылку на конкретный фрейм или слой. Удалённый сервер умеет также изменять макеты, поэтому подтверждайте такие действия вручную. На бесплатном плане и для мест View/Collab действуют строгие лимиты чтения.

## 7. Sentry — анализ ошибок

**1. Репозиторий:** [getsentry/toolkit](https://github.com/getsentry/toolkit)

**2. Какие задачи решает.** Находить ошибки приложения, читать стек вызовов и сопоставлять сбои с кодом и релизами. Прежний репозиторий `getsentry/sentry-mcp` переехал в `getsentry/toolkit`.

**3. Установка.** Для облачного Sentry достаточно аккаунта. Для локального подключения можно установить Sentry CLI:

```bash
npm install -g sentry@4.9.0
sentry auth login
```

**4. Подключение к Claude Code.**

Облачный Sentry с доступом только к просмотру:

```bash
claude mcp add --transport http sentry 'https://mcp.sentry.dev/mcp?access=inspect'
claude mcp login sentry
```

**5. Проверка в Claude Code.**

```text
Через Sentry MCP найди нерешённые ошибки за последние 24 часа и объясни причину самой частой из них.
```

**Безопасность и особенности.** Параметр `access=inspect` ограничивает набор инструментов просмотром. В событиях Sentry могут быть персональные данные, поэтому не пересылайте отчёты третьим лицам.

Локальный вариант для одного проекта, в том числе для собственного сервера Sentry (для него выполните `sentry auth login --url https://sentry.example.com`):

```bash
claude mcp add sentry --transport stdio --env 'MCP_ACCESS=inspect' -- sentry mcp [организация/проект]
```

Замените `[организация/проект]` на реальные идентификаторы, например `acme/web`. Выберите один из вариантов подключения.

## 8. Sequential Thinking — декомпозиция задач

**1. Репозиторий:** [modelcontextprotocol/servers/src/sequentialthinking](https://github.com/modelcontextprotocol/servers/tree/main/src/sequentialthinking)

**2. Какие задачи решает.** Разбивать сложную задачу на этапы, рассматривать альтернативные гипотезы и пересматривать план по мере появления новых данных.

**3. Установка.** Нужен Node.js 24 или новее.

```bash
npm install -g @modelcontextprotocol/server-sequential-thinking@2.2.2
```

**4. Подключение к Claude Code.**

```bash
claude mcp add sequential-thinking -- mcp-server-sequential-thinking
```

**5. Проверка в Claude Code.**

```text
Используй Sequential Thinking: разбей перенос приложения с REST на GraphQL на этапы, укажи риски и предложи план отката. Код пока не меняй.
```

**Безопасность и особенности.** Сервер помогает структурировать рассуждение и не проверяет факты самостоятельно. Для простых задач достаточно обычного запроса к Claude Code.

## 9. Docker — контейнеры и образы

**1. Репозиторий:** [docker/hub-mcp](https://github.com/docker/hub-mcp)

**2. Какие задачи решает.** Официальный Docker Hub MCP ищет образы, показывает теги и сведения о репозиториях Docker Hub. Он помогает выбрать базовый образ для контейнера. Репозиторий `docker/mcp-gateway` архивирован, поэтому в этом каталоге он не используется.

**3. Установка.** Нужны Git и Node.js 22 или новее. Соберите официальный сервер:

```bash
mkdir -p "$HOME/mcp-tools"
git clone https://github.com/docker/hub-mcp.git "$HOME/mcp-tools/docker-hub-mcp"
cd "$HOME/mcp-tools/docker-hub-mcp"
npm ci
npm run build
```

**4. Подключение к Claude Code.**

Вернитесь в папку своего проекта и выполните:

```bash
claude mcp add docker-hub -- node "$HOME/mcp-tools/docker-hub-mcp/dist/index.js" --transport=stdio
```

**5. Проверка в Claude Code.**

```text
Через Docker Hub MCP найди официальный образ Node.js и покажи несколько доступных тегов для Node.js 24.
```

**Безопасность и особенности.** Без токена сервер работает с публичными данными Docker Hub. Docker Hub MCP не управляет запущенными контейнерами. Для просмотра локальных контейнеров подключите дополнительный сервер сообщества `dboeckli/mcp-server-docker`: он опубликован в MCP Registry и поддерживает режим только для чтения. Это неофициальный проект, не связанный с Docker, Inc.

**Дополнительно: локальные контейнеры.** Репозиторий: https://github.com/dboeckli/mcp-server-docker. Запустите Docker Desktop или Docker Engine.

```bash
uv tool install --python 3.12 mcp-server-docker-dboeckli==0.17.0
claude mcp add docker -- uvx --python 3.12 --from mcp-server-docker-dboeckli==0.17.0 mcp-server-docker --read-only
```

Проверка в Claude Code:

```text
Через Docker MCP покажи все локальные контейнеры и их состояние. Для остановленного контейнера прочитай последние строки логов.
```

Если на macOS сервер не находит Docker, узнайте адрес сокета командой `docker context inspect --format '{{.Endpoints.docker.Host}}'` и передайте его серверу через переменную `DOCKER_HOST`. Доступ к Docker-сокету даёт широкие права на компьютере; режим `--read-only` ограничивает инструменты сервера, но не является полной изоляцией. Используйте локальное окружение разработки.

## 10. Fetch — чтение веб-страниц

**1. Репозиторий:** [modelcontextprotocol/servers/src/fetch](https://github.com/modelcontextprotocol/servers/tree/main/src/fetch)

**2. Какие задачи решает.** Загружать публичные веб-страницы и преобразовывать их в Markdown: читать заметки о релизе, спецификации и статьи без запуска браузера.

**3. Установка.** Нужен `uv`. Для Fetch требуется Python 3.11.5 или новее.

```bash
uv tool install --python 3.12 mcp-server-fetch==2026.12.25
```

**4. Подключение к Claude Code.**

```bash
claude mcp add fetch -- uvx --python 3.12 mcp-server-fetch==2026.12.25
```

**5. Проверка в Claude Code.**

```text
Через Fetch MCP загрузи https://example.com и кратко перескажи содержимое страницы.
```

**Безопасность и особенности.** По умолчанию сервер блокирует локальные и внутренние адреса; оставьте эту защиту включённой. Fetch не выполняет JavaScript: для динамических страниц используйте Playwright. У Claude Code также есть встроенный инструмент WebFetch, поэтому отдельный сервер подключайте при необходимости.
