#!/usr/bin/env python3
"""Внутренний аудит сайта для учебного набора GEO/SEO. Не является оценкой Google."""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

AI_BOTS = ("GPTBot", "Google-Extended", "ClaudeBot", "PerplexityBot", "Googlebot")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._in_title = False
        self.h1 = []
        self._in_h1 = False
        self.canonical = ""
        self.viewport = ""
        self.robots = ""
        self.links = []
        self.jsonld = []
        self._in_ld = False
        self._ld = []
        self.text = []
        self.lang = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang", "")
        if tag == "title":
            self._in_title = True
        if tag == "h1":
            self._in_h1 = True
            self.h1.append("")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href", "")
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = a.get("content", "")
        if tag == "meta" and a.get("name") == "robots":
            self.robots = a.get("content", "")
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True
            self._ld = []

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "h1":
            self._in_h1 = False
        if tag == "script" and self._in_ld:
            self._in_ld = False
            self.jsonld.append("".join(self._ld))

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_h1 and self.h1:
            self.h1[-1] += data
        if self._in_ld:
            self._ld.append(data)
        if data.strip():
            self.text.append(data.strip())


def load_local(root: Path):
    pages = {}
    for path in sorted(root.rglob("*.html")):
        pages[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8")
    robots = (root / "robots.txt").read_text(encoding="utf-8") if (root / "robots.txt").exists() else ""
    sitemap = (root / "sitemap.xml").read_text(encoding="utf-8") if (root / "sitemap.xml").exists() else ""
    return pages, robots, sitemap


def fetch(url: str) -> str:
    req = Request(url, headers={"User-Agent": "geo-seo-audit/1.0"})
    with urlopen(req, timeout=15) as res:
        return res.read().decode("utf-8", "replace")


def load_url(start: str, limit: int = 12):
    origin = "{0.scheme}://{0.netloc}".format(urlparse(start))
    robots = sitemap = ""
    try:
        robots = fetch(origin + "/robots.txt")
    except Exception:
        pass
    try:
        sitemap = fetch(origin + "/sitemap.xml")
    except Exception:
        pass
    queue = [start]
    pages = {}
    while queue and len(pages) < limit:
        url = queue.pop(0)
        if url in pages:
            continue
        try:
            html = fetch(url)
        except Exception as exc:
            pages[url] = f"<!-- fetch error: {exc} -->"
            continue
        pages[url] = html
        parsed = Page()
        parsed.feed(html)
        for href in parsed.links:
            full = urljoin(url, href).split("#")[0]
            if urlparse(full).netloc == urlparse(origin).netloc and full not in pages and full not in queue:
                queue.append(full)
    return pages, robots, sitemap


def robots_rules(text: str):
    blocks, current = [], {"agents": [], "disallow": []}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if current["agents"] and current["disallow"]:
                blocks.append(current)
                current = {"agents": [], "disallow": []}
            current["agents"].append(value)
        elif key == "disallow":
            current["disallow"].append(value)
    if current["agents"]:
        blocks.append(current)
    return blocks


def blocked(robots: str, agent: str) -> bool:
    specific = general = False
    for block in robots_rules(robots):
        agents = [a.lower() for a in block["agents"]]
        denies_all = any(rule == "/" for rule in block["disallow"])
        if agent.lower() in agents and denies_all:
            specific = True
        if "*" in agents and denies_all:
            general = True
    return specific or (general and agent.lower() not in {a.lower() for b in robots_rules(robots) for a in b["agents"]})


def audit(pages, robots, sitemap, base: str):
    findings = []
    titles = {}
    parsed_pages = {}
    for name, html in pages.items():
        page = Page()
        page.feed(html)
        parsed_pages[name] = page
        titles.setdefault(page.title.strip(), []).append(name)
        if not page.title.strip():
            findings.append(("Critical", name, "Нет title"))
        if len(page.h1) != 1:
            findings.append(("High", name, f"Ожидался один H1, найдено {len(page.h1)}"))
        if not page.canonical:
            findings.append(("High", name, "Нет canonical"))
        if not page.viewport:
            findings.append(("Medium", name, "Нет viewport"))
        if "noindex" in page.robots.lower():
            findings.append(("Critical", name, "Страница закрыта meta robots noindex"))
        if not page.jsonld:
            findings.append(("Medium", name, "Нет JSON-LD"))
        for block in page.jsonld:
            try:
                json.loads(block)
            except json.JSONDecodeError:
                findings.append(("High", name, "JSON-LD не разбирается"))
        words = len(" ".join(page.text).split())
        if words < 40:
            findings.append(("Medium", name, f"Мало текста: {words} слов"))
        first = " ".join(page.text[:2])
        if first and len(first.split()) > 40:
            findings.append(("Low", name, "Первый абзац не даёт короткий прямой ответ"))

    for title, names in titles.items():
        if title and len(names) > 1:
            findings.append(("High", ", ".join(names), f"Одинаковый title: {title}"))

    names = set(pages)
    for name, page in parsed_pages.items():
        for href in page.links:
            if href.startswith(("http://", "https://", "mailto:", "#")):
                if href.startswith("http") and urlparse(href).netloc and urlparse(base).netloc and urlparse(href).netloc != urlparse(base).netloc:
                    continue
                target = urlparse(urljoin(base + "/" + name, href)).path.lstrip("/")
            else:
                target = urljoin(name, href).split("#")[0]
            if target and target not in names and not target.endswith("/"):
                # local folder audit uses relative html names
                if not base.startswith("http") and target not in names:
                    findings.append(("High", name, f"Битая внутренняя ссылка: {href}"))

    if not robots:
        findings.append(("Critical", "robots.txt", "Файл не найден"))
    else:
        if "sitemap:" not in robots.lower():
            findings.append(("Medium", "robots.txt", "Нет ссылки на sitemap"))
        if blocked(robots, "Googlebot") or blocked(robots, "*"):
            findings.append(("Critical", "robots.txt", "Обход сайта закрыт для роботов"))
        for bot in AI_BOTS:
            if bot != "Googlebot" and blocked(robots, bot):
                findings.append(("High", "robots.txt", f"{bot} закрыт от обхода"))
    if not sitemap:
        findings.append(("High", "sitemap.xml", "Карта сайта не найдена"))

    weights = {"Critical": 18, "High": 10, "Medium": 5, "Low": 2}
    penalty = min(100, sum(weights[level] for level, _, _ in findings))
    technical = max(0, 100 - penalty)
    return findings, technical


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Использование: python3 audit.py <папка-сайта|https://адрес>")
    target = sys.argv[1]
    if target.startswith("http://") or target.startswith("https://"):
        pages, robots, sitemap = load_url(target)
        base = target
    else:
        root = Path(target)
        pages, robots, sitemap = load_local(root)
        base = root.as_posix()
    findings, technical = audit(pages, robots, sitemap, base)
    order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    findings.sort(key=lambda item: order[item[0]])
    print(f"Страниц проверено: {len(pages)}")
    print(f"Внутренний индекс технического состояния: {technical}/100")
    print("Это учебная диагностика набора, не оценка Google, ChatGPT или другого поисковика.")
    print("Видимость в ответах AI этим запуском не измеряется.")
    if not findings:
        print("Автоматические проверки не нашли замечаний.")
    for level, where, text in findings:
        print(f"- {level}: {where}: {text}")


if __name__ == "__main__":
    main()
