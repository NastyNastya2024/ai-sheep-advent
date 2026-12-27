#!/usr/bin/env python3
import json, re, subprocess, tempfile, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BUILD, SITE = ROOT / "build", ROOT / "site"
REG = "/System/Library/Fonts/Supplemental/Arial.ttf"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
W, H = 1280, 720

def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else REG, size)

def clean(s):
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", s)
    return s.replace("`", "").replace("**", "").replace("##", "").strip()

def wrap(draw, text, f, width):
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            test = (line + " " + word).strip()
            if draw.textlength(test, font=f) <= width:
                line = test
            else:
                if line:
                    lines.append(line)
                line = word
        lines.append(line)
    return lines

def text_block(d, xy, text, size, width, color="#f3ecdf", bold=False, max_h=500):
    while size > 16:
        f = font(size, bold)
        lines = wrap(d, text, f, width)
        if len(lines) * size * 1.3 <= max_h:
            break
        size -= 2
    f = font(size, bold)
    x, y = xy
    for line in wrap(d, text, f, width):
        d.text((x, y), line, font=f, fill=color)
        y += int(size * 1.3)
    return y

def workflow_chain(wf):
    nodes = {n["name"]: n for n in wf["nodes"] if not n["type"].endswith("stickyNote")}
    incoming = set()
    edges = {}
    for src, kinds in wf.get("connections", {}).items():
        for group in kinds.get("main", []) or []:
            for c in group or []:
                edges.setdefault(src, []).append(c["node"])
                incoming.add(c["node"])
    starts = [n for n in nodes if n not in incoming]
    manual = [n for n in starts if "manual" in nodes[n]["type"].lower()]
    cur = (manual or starts or list(nodes))[0]
    chain = []
    while cur and cur not in chain:
        chain.append(cur)
        nxt = edges.get(cur, [])
        cur = nxt[0] if nxt else None
    if len(chain) > 6:
        idx = [round(i * (len(chain) - 1) / 5) for i in range(6)]
        chain = [chain[i] for i in idx]
    return chain

def render(day, title, scene, index, total, chain=None):
    im = Image.new("RGB", (W, H), "#171613")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 8), fill="#c9a96d")
    d.text((64, 38), f"AI SHEEP ADVENT   /   ДЕНЬ {day:02d}", font=font(20, True), fill="#e6cf9f")
    d.text((1120, 38), f"{index + 1} / {total}", font=font(20), fill="#bdb4a3")
    text_block(d, (64, 88), title, 30, 1150, "#c9c0ae", max_h=80)
    d.line((64, 174, 1216, 174), fill="#443d30", width=1)

    heading, body = scene
    d.ellipse((64, 211, 124, 271), fill="#e6cf9f")
    num = str(index + 1)
    d.text((94, 241), num, font=font(28, True), fill="#171613", anchor="mm")
    text_block(d, (146, 211), heading, 42, 1060, "#f3e3bd", True, max_h=112)
    text_block(d, (146, 330), body, 32, 1040, "#f3ecdf", max_h=190 if chain else 290)

    if chain:
        gap = 24
        bw = (1152 - gap * (len(chain) - 1)) / len(chain)
        active = min(len(chain) - 1, round(index * (len(chain) - 1) / max(1, total - 1)))
        for i, name in enumerate(chain):
            x = 64 + i * (bw + gap)
            fill = "#4a3d27" if i == active else "#292722"
            d.rounded_rectangle((x, 535, x + bw, 647), radius=12, fill=fill,
                                outline="#e6cf9f" if i == active else "#514a3d", width=2)
            text_block(d, (x + 12, 550), name, 19, bw - 24, max_h=88)
            if i < len(chain) - 1:
                ax = x + bw + 4
                d.line((ax, 591, ax + 15, 591), fill="#c9a96d", width=2)
                d.polygon([(ax + 16, 591), (ax + 9, 585), (ax + 9, 597)], fill="#c9a96d")

    for i in range(total):
        x0 = 64 + i * 1152 / total
        d.rectangle((x0, 680, x0 + 1152 / total - 8, 685),
                    fill="#e6cf9f" if i <= index else "#443d30")
    return im

def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())

def make_video(job):
    day, slug, title, label, scenes, chain = job
    outdir = SITE / "gifts" / f"day-{day:02d}" / "videos"
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / f"{slug}.mp4"
    poster = outdir / f"{slug}.jpg"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        clips = []
        for i, scene in enumerate(scenes):
            img = render(day, title, scene, i, len(scenes), chain)
            ip = td / f"{i}.png"
            img.save(ip)
            if i == 0:
                img.save(poster, quality=85)
            audio = td / f"{i}.aiff"
            narration = f"{scene[0]}. {scene[1]}"
            subprocess.run(["say", "-v", "Milena", "-r", "185", "-o", str(audio), narration], check=True)
            dur = duration(audio) + 0.8
            clip = td / f"{i}.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "12", "-i", str(ip),
                "-i", str(audio), "-t", f"{dur:.2f}",
                "-vf", f"fade=t=in:st=0:d=0.3,fade=t=out:st={dur-0.3:.2f}:d=0.3,format=yuv420p",
                "-af", "apad", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
                "-crf", "28", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "1",
                str(clip)
            ], check=True)
            clips.append(clip)
        listing = td / "list.txt"
        listing.write_text("".join(f"file '{c}'\n" for c in clips))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", str(listing), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    print("Video:", out.relative_to(SITE), flush=True)
    return day, {
        "href": out.relative_to(SITE).as_posix(),
        "poster": poster.relative_to(SITE).as_posix(),
        "label": label,
    }

GENERAL = {
1: [
 ("Скачайте материалы", "Откройте первый подарок и скачайте полный набор. В архиве есть инструкция, конфигурация подключения и промпт для контент-агента."),
 ("Подключите три сервиса", "Подключите Notion, Google Drive и Apify по инструкции из PDF. Затем проверьте каждое подключение запросом на чтение."),
 ("Запустите контент-агента", "Создайте базу в Notion, укажите тему в готовом промпте и отправьте его ассистенту."),
 ("Проверьте результат", "Откройте карточку в Notion. Проверьте сценарий Reels и источники, затем одобрите материал.")],
2: [
 ("Распакуйте навыки", "Скачайте архив второго дня. Каждый навык находится в отдельной папке с файлом SKILL.md."),
 ("Установите три навыка", "Скопируйте папки debugger, test-writer и documentation-writer в каталог .claude/skills вашего проекта."),
 ("Выполните три задачи", "Запустите Claude Code в проекте. Попросите его найти ошибку, написать тесты и подготовить документацию, используя соответствующий навык."),
 ("Проверьте изменения", "Просмотрите изменения и запустите тесты. Подробные примеры запросов находятся в инструкции.")],
3: [
 ("Измерьте исходный расход", "Выберите одну типовую задачу и запишите расход токенов до оптимизации."),
 ("Сократите контекст", "Передавайте только нужные фрагменты файлов и краткую сводку диалога. Постоянные инструкции сохраните в CLAUDE.md."),
 ("Ограничьте ответ", "Укажите формат и объём ответа. Для простых задач выберите более лёгкую модель."),
 ("Сравните результаты", "Повторите задачу и сравните расход токенов и качество ответа. Экономия зависит от модели и сценария.")],
4: [
 ("Выберите инструменты", "Для практики подключите GitHub, Context7 и Playwright. Команды установки находятся в каталоге четвёртого дня."),
 ("Проверьте подключение", "В Claude Code выполните команду /mcp и убедитесь, что серверы подключены."),
 ("Найдите и исправьте проблему", "Попросите ассистента изучить задачу в GitHub, проверить документацию библиотеки и предложить исправление."),
 ("Проверьте страницу в браузере", "Попросите ассистента открыть локальное приложение через Playwright и проверить исправленный сценарий.")],
5: [
 ("Выберите промпт", "Откройте текстовый файл с двадцатью промптами. Они разделены на пять категорий."),
 ("Подставьте свои данные", "Скопируйте промпт в Cursor и замените значения в квадратных скобках сведениями о вашем проекте."),
 ("Добавьте контекст", "Укажите нужные файлы и приложите текст ошибки, если исправляете проблему."),
 ("Проверьте ответ", "Сравните результат с ожидаемым примером. При необходимости уточните запрос и повторите проверку.")],
6: [
 ("Выберите шаблон", "Скачайте шаблон для вашего стека: React, Next.js, FastAPI или PostgreSQL."),
 ("Создайте файл проекта", "Сохраните шаблон в корне проекта под именем CLAUDE.md и замените примеры реальными сведениями."),
 ("Оставьте только нужное", "Удалите разделы, которые не относятся к проекту. Не записывайте в файл пароли и ключи."),
 ("Проверьте чтение инструкций", "Запустите новую сессию Claude Code и попросите перечислить основные правила проекта.")],
8: [
 ("Выберите репозиторий", "Если вы начинаете, начните с трёх проектов, рекомендованных в каталоге для новичков."),
 ("Установите инструмент", "Создайте отдельное окружение и выполните команды установки выбранного проекта."),
 ("Запустите пример", "Скопируйте пример использования из каталога и запустите его с небольшим набором данных."),
 ("Проверьте лицензию", "Перед использованием в коммерческом продукте прочитайте условия лицензии и ограничения проекта.")],
9: [
 ("Скачайте шаблон агента", "Распакуйте архив девятого дня и откройте инструкцию по запуску."),
 ("Изучите архитектуру", "Агент составляет план, выбирает инструменты, анализирует результаты и сохраняет контекст."),
 ("Запустите исследование", "Запустите демонстрационный режим, затем подключите модель по инструкции и задайте тему исследования."),
 ("Проверьте отчёт", "Сверьте выводы отчёта с указанными источниками. Настройте ограничения числа шагов и обработку ошибок.")],
10: [
 ("Выберите идею", "Найдите проблему пользователей, проведите интервью и сравните идеи с помощью таблицы оценки."),
 ("Составьте PRD", "Заполните шаблон требований и ограничьте первую версию одной основной функцией."),
 ("Создайте первую версию", "Передайте PRD и промпт для MVP в Cursor или Claude Code. Создавайте интерфейс, сервер и базу данных последовательно."),
 ("Подготовьте запуск", "Протестируйте приложение, проверьте экономику продукта и пройдите чек-лист запуска.")],
}

def workflow_scenes(path):
    wf = json.loads(path.read_text())
    note = next((n["parameters"].get("content", "") for n in wf["nodes"] if n["type"].endswith("stickyNote")), "")
    steps = [clean(re.sub(r"^\d+\.\s*", "", line)) for line in note.splitlines() if re.match(r"^\d+\.", line)]
    scenes = [("Импортируйте workflow", f"Создайте новый workflow в n8n. Откройте меню в правом верхнем углу, выберите импорт из файла и укажите {path.name}.")]
    titles = {
        "01": ["Настройте подключения", "Укажите чат Telegram", "Выберите место сохранения", "Отправьте тему"],
        "02": ["Настройте подключения", "Укажите чат Telegram", "Настройте отбор новостей", "Включите расписание"],
        "03": ["Настройте подключения", "Выберите таблицу", "Учтите обработку писем", "Проверьте черновик"],
        "04": ["Добавьте компании", "Настройте подключения", "Запустите исследование", "Проверьте результат"],
        "05": ["Настройте подключения", "Выберите страницу Notion", "Загрузите документ", "Защитите форму"],
    }[path.name[:2]]
    replacements = {
        "Подключите credentials во всех нодах.": "Откройте каждый узел, которому нужен доступ к сервису, и выберите или создайте учётные данные.",
        "Укажите ALLOWED_CHAT_ID в ноде «Подготовить тему».": "В узле «Подготовить тему» укажите идентификатор своего чата Telegram в переменной ALLOWED_CHAT_ID.",
    }
    for i, step in enumerate(steps[:4]):
        step = replacements.get(step, step)
        step = step.replace("credentials", "учётные данные").replace("нодах", "узлах").replace("ноде", "узле").replace("ноды", "узлы")
        scenes.append((titles[min(i, len(titles)-1)], step))
    if path.name.startswith("05"):
        scenes.append(("Проверьте результат", "После обработки откройте Notion и проверьте сохранённое резюме документа и ключевые выводы."))
    else:
        scenes.append(("Запустите тест", "Сохраните workflow и запустите его вручную. Проверьте результат каждого узла и сохранённые данные. После успешной проверки включите автоматический запуск, если он нужен."))
    return wf, scenes

def main():
    days = [int(x) for x in sys.argv[1:]] or list(range(1, 11))
    jobs = []
    for day in days:
        src = BUILD / f"day-{day:02d}"
        meta = json.loads((src / "meta.json").read_text())
        if day == 7:
            for i, p in enumerate(sorted((src / "files").glob("0[1-5]-*.json")), 1):
                wf, scenes = workflow_scenes(p)
                prepared = meta.get("video_steps", [])
                if i <= len(prepared):
                    steps = prepared[i-1]["steps"]
                    heads = ["Импорт и подключение", "Настройка", "Первый запуск", "Проверка результата"]
                    scenes = [(heads[j] if j < len(heads) else f"Шаг {j+1}", step) for j, step in enumerate(steps)]
                    scenes[0] = ("Импорт и подключение", f"В n8n создайте новый workflow и импортируйте файл {p.name} через меню в правом верхнем углу. " + steps[0].replace("Импортируйте JSON и подключите", "Затем подключите"))
                title = wf["name"].replace("AI Sheep — ", "")
                jobs.append((day, p.stem, title, f"Видеоинструкция: {title}", scenes, workflow_chain(wf)))
        else:
            jobs.append((day, "guide", meta["title"], "Короткая видеоинструкция", GENERAL[day], None))
    results = {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for day, v in ex.map(make_video, jobs):
            results.setdefault(day, []).append(v)
    for day, videos in results.items():
        (SITE / "gifts" / f"day-{day:02d}" / "videos.json").write_text(json.dumps(videos, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
