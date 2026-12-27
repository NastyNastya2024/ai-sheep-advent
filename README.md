# AI SHEEP ADVENT

Отдельный статический сайт с адвент-календарём из десяти подарков.

Сайт: https://nastynastya2024.github.io/ai-sheep-advent/

## Запуск

```bash
cd site
python3 -m http.server 8765 --bind 127.0.0.1
```

Откройте http://127.0.0.1:8765. Для публикации разместите содержимое папки `site` на любом статическом хостинге.

## Сборка

Исходные материалы находятся в `build/day-01` … `build/day-10`.

```bash
python3 build/build.py
```

Видео создаются на macOS с помощью `python3 build/videos.py` (нужны ffmpeg, Pillow и голос Milena).
