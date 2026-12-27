#!/usr/bin/env python3
"""Research Agent: демо, реальный поиск без LLM и полный режим с LLM."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from agent_template import (
    Agent, Limits, Memory, RetryableError, StopAgent, Tool, ToolError,
)

BASE = Path(__file__).resolve().parent
USER_AGENT = "AISheepAdventResearch/1.0 (educational research agent)"
STOP_WORDS = set(
    "и в во на с со по для из к о об от до за или а но что как это этот эта "
    "the a an of in on for to and or is are".split()
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("ё", "е")).strip()


def tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zа-я0-9]+", normalize(text))
    return {w[:5] if len(w) > 5 else w for w in words if w not in STOP_WORDS}


def safe_url(url: object) -> bool:
    if not isinstance(url, str):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
        )
    except ValueError:
        return False


def domain(url: str) -> str:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(url: str, *, payload: dict | None = None,
                 headers: dict | None = None, timeout: float = 30) -> dict:
    """Один HTTP-запрос. Повторы выполняет вызывающий код."""
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    request_headers.update(headers or {})
    if data is not None:
        request_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=request_headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=timeout) as resp:
            raw = resp.read(3_000_001)
        if len(raw) > 3_000_000:
            raise ToolError("Ответ сервера превышает допустимый размер.")
        result = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code == 429 or 500 <= code <= 599:
            raise RetryableError(f"Временная ошибка HTTP {code}.") from None
        raise ToolError(f"Запрос отклонён: HTTP {code}. Проверьте настройки API.") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
        raise RetryableError(f"Сетевая ошибка: {type(exc).__name__}.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ToolError("Сервер вернул некорректный JSON.") from None
    if not isinstance(result, dict):
        raise ToolError("Сервер вернул неожиданную структуру данных.")
    if "error" in result:
        raise ToolError("API сообщил об ошибке. Проверьте параметры запроса.")
    return result


def parse_model_json(content: str) -> dict:
    content = content.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content, flags=re.S)
    if fenced:
        content = fenced.group(1)
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        raise ToolError("Модель вернула ответ, который не является JSON.") from None
    if not isinstance(data, dict):
        raise ToolError("Модель должна вернуть JSON-объект.")
    return data


class LLM:
    def __init__(self, max_calls: int = 8):
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", "")
        self.model = os.getenv("LLM_MODEL", "")
        parsed = urllib.parse.urlsplit(self.base_url)
        local = parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if not (safe_url(self.base_url) or local):
            raise ValueError("LLM_BASE_URL должен использовать HTTPS или локальный HTTP.")
        if not self.model:
            raise ValueError("Укажите модель в переменной окружения LLM_MODEL.")
        if not self.key and not local:
            raise ValueError("Укажите ключ в LLM_API_KEY или OPENAI_API_KEY.")
        self.max_calls = max_calls
        self.calls = 0

    def ask(self, agent: "ResearchAgent", instruction: str, data: dict) -> dict:
        import time

        messages = [
            {"role": "system", "content": agent.state["instructions"] + "\n\n" + instruction},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
        ]
        last_error: Exception | None = None
        for attempt in range(2):
            timeout = min(45, agent.remaining())
            if self.calls >= self.max_calls:
                raise StopAgent("Достигнут лимит обращений к языковой модели.")
            self.calls += 1
            headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
            try:
                result = request_json(
                    self.base_url + "/chat/completions",
                    payload={"model": self.model, "messages": messages},
                    headers=headers,
                    timeout=timeout,
                )
                try:
                    content = result["choices"][0]["message"]["content"]
                except (KeyError, IndexError, TypeError):
                    raise ToolError("Неожиданный формат ответа языковой модели.") from None
                if not isinstance(content, str):
                    raise ToolError("Модель вернула пустой ответ.")
                return parse_model_json(content)
            except (RetryableError, ToolError) as exc:
                last_error = exc
                # Ошибки авторизации и неверные параметры повторять не нужно.
                if isinstance(exc, ToolError) and "HTTP" in str(exc):
                    break
                if attempt == 0:
                    time.sleep(min(0.5, agent.remaining()))
        raise ToolError(f"Ошибка языковой модели: {last_error}")


class Sources:
    def __init__(self, provider: str, language: str = "ru"):
        self.provider = provider
        self.language = language
        self.agent: ResearchAgent | None = None
        self.cache: dict[str, dict] = {}
        self.demo = []
        if provider == "demo":
            self.demo = json.loads((BASE / "demo-sources.json").read_text(encoding="utf-8"))
        if provider == "tavily" and not os.getenv("TAVILY_API_KEY"):
            raise ValueError("Для поиска Tavily укажите TAVILY_API_KEY.")

    def http(self, url: str, **kwargs) -> dict:
        assert self.agent is not None
        return request_json(url, timeout=min(20, self.agent.remaining()), **kwargs)

    def wiki(self, **params) -> dict:
        params.update({"action": "query", "format": "json"})
        url = f"https://{self.language}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
        return self.http(url)

    def search(self, query: str) -> list[dict]:
        if len(query) > 300:
            raise ToolError("Поисковый запрос длиннее 300 символов.")
        if self.provider == "demo":
            # Дополнительные слова плана не меняют исходную тему демопоиска.
            assert self.agent is not None
            wanted = tokens(self.agent.state["task"])
            scored = []
            for item in self.demo:
                haystack = tokens(item["title"] + " " + item["content"])
                overlap = len(wanted & haystack)
                if overlap:
                    scored.append((overlap, item))
            scored.sort(key=lambda pair: -pair[0])
            found = [
                {"title": item["title"], "url": item["url"], "content": item["content"]}
                for _, item in scored[:3]
            ]
        elif self.provider == "wikipedia":
            data = self.wiki(list="search", srsearch=query, srlimit=3, srnamespace=0)
            try:
                found = []
                for item in data["query"]["search"]:
                    title = item["title"]
                    url = (
                        f"https://{self.language}.wikipedia.org/wiki/"
                        + urllib.parse.quote(title.replace(" ", "_"), safe="")
                    )
                    found.append({"title": title, "url": url, "pageid": str(item["pageid"])})
            except (KeyError, TypeError):
                raise ToolError("Неожиданный формат ответа Википедии.") from None
        elif self.provider == "tavily":
            data = self.http(
                "https://api.tavily.com/search",
                payload={
                    "query": query,
                    "search_depth": "basic",
                    "max_results": 3,
                    "include_raw_content": True,
                },
                headers={"Authorization": f"Bearer {os.environ['TAVILY_API_KEY']}"},
            )
            if not isinstance(data.get("results"), list):
                raise ToolError("Неожиданный формат ответа Tavily.")
            found = []
            for item in data["results"]:
                if not isinstance(item, dict):
                    continue
                raw = item.get("raw_content")
                content = raw if isinstance(raw, str) and raw.strip() else item.get("content", "")
                found.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": content,
                })
        else:
            raise ToolError(f"Неизвестный источник поиска: {self.provider}")

        output = []
        for item in found:
            if not isinstance(item, dict) or not safe_url(item.get("url")):
                continue
            url = item["url"]
            title = str(item.get("title") or url)[:300]
            self.cache.setdefault(url, {**item, "title": title})
            output.append({"title": title, "url": url})
        return output

    def read(self, url: str) -> dict:
        if url not in self.cache:
            raise ToolError("Можно читать только источники, найденные на этапе поиска.")
        item = self.cache[url]
        if self.provider == "wikipedia":
            data = self.wiki(
                prop="extracts", explaintext=1, pageids=item["pageid"], redirects=1
            )
            try:
                page = data["query"]["pages"][item["pageid"]]
                content = page.get("extract", "")
            except (KeyError, TypeError, AttributeError):
                raise ToolError("Не удалось прочитать статью Википедии.") from None
        else:
            content = item.get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise ToolError(f"Источник не содержит текста: {url}")
        return {"title": item["title"], "url": url, "content": content[:6000]}


def md(text: object) -> str:
    """Экранирует разметку в тексте, полученном из внешних данных."""
    value = re.sub(r"\s+", " ", str(text)).strip()
    value = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_\[\]|])", r"\\\1", value)


def link(title: str, url: str) -> str:
    encoded = urllib.parse.quote(url, safe=":/?&=%#@+;,~-._")
    return f"[{md(title)}]({encoded})"


class ResearchAgent(Agent):
    def __init__(self, sources: Sources, memory: Memory, llm: LLM | None = None,
                 limits: Limits | None = None, verbose: bool = True, max_sources: int = 6):
        tools = [
            Tool("search", "Найти источники по поисковому запросу", {"query": str}, sources.search),
            Tool("read", "Прочитать найденный источник", {"url": str}, sources.read),
        ]
        super().__init__(
            (BASE / "system-prompt.txt").read_text(encoding="utf-8"),
            tools, memory, limits or Limits(max_steps=18), verbose,
        )
        self.sources = sources
        sources.agent = self
        self.llm = llm
        self.max_sources = max_sources

    def run(self, text: str) -> str:
        self.discovered: dict[str, dict] = {}
        self.read_sources: dict[str, dict] = {}
        self.findings: list[dict] = []
        self.comparison = ""
        self.summary = ""
        self.open_questions: list[str] = []
        self.rejected = 0
        self.fallback_added = False
        return super().run(text)

    def previous_context(self) -> list[dict]:
        wanted = tokens(self.state["task"])
        related = []
        for item in reversed(self.memory.items):
            task = item.get("task", "")
            if isinstance(task, str) and wanted & tokens(task):
                related.append({"task": task, "summary": str(item.get("summary", ""))[:1500]})
        return related[:2]

    def default_plan(self, task: str) -> list[dict]:
        if self.sources.language == "en":
            suffixes = ["", " applications", " limitations"]
        else:
            suffixes = ["", " применение", " ограничения"]
        return [{"action": "search", "query": (task[:270] + suffix)} for suffix in suffixes]

    def task_planner(self, task: str) -> list[dict]:
        if not self.llm:
            return self.default_plan(task)
        try:
            data = self.llm.ask(
                self,
                'Этап: планирование. Верни JSON {"queries": ["запрос 1", "запрос 2", "запрос 3"]}. '
                "Составь от 1 до 3 коротких поисковых запросов. Первый запрос должен быть "
                "основным названием темы. Используй язык, указанный в поле language.",
                {
                    "topic": task,
                    "language": self.sources.language,
                    "previous_research": self.previous_context(),
                    "tools": [
                        {"name": t.name, "description": t.description}
                        for t in self.tools.values()
                    ],
                },
            )
            queries = data.get("queries")
            if not isinstance(queries, list):
                raise ToolError("План модели не содержит списка queries.")
            clean = []
            for query in queries:
                if isinstance(query, str) and query.strip() and len(query.strip()) <= 300:
                    if query.strip() not in clean:
                        clean.append(query.strip())
            if not clean:
                raise ToolError("Модель вернула пустой план.")
            return [{"action": "search", "query": q} for q in clean[:3]]
        except ToolError as exc:
            self.error(f"{exc} Используется базовый план.")
            return self.default_plan(task)

    def tool_selection(self, step: dict) -> tuple[str, dict]:
        action = step.get("action")
        if action == "search":
            return "search", {"query": step.get("query", "")}
        if action == "read":
            return "read", {"url": step.get("url", "")}
        raise ToolError(f"Неизвестное действие плана: {action}")

    def result_analysis(self, step: dict, result) -> None:
        if step["action"] == "search":
            new_reads = []
            for item in result:
                url = item["url"]
                if url in self.discovered or len(self.discovered) >= self.max_sources:
                    continue
                source_id = f"S{len(self.discovered) + 1}"
                self.discovered[url] = {"id": source_id, **item}
                new_reads.append({"action": "read", "url": url})
            position = self.current_index + 1
            self.state["plan"][position:position] = new_reads
            if not self.discovered and not self.fallback_added:
                self.fallback_added = True
                words = [w for w in re.findall(r"\w+", self.state["task"]) if normalize(w) not in STOP_WORDS]
                shorter = " ".join(words[:2])
                planned = {s.get("query") for s in self.state["plan"]}
                if shorter and shorter not in planned:
                    self.state["plan"].append({"action": "search", "query": shorter})
        elif step["action"] == "read":
            source = self.discovered[step["url"]]
            self.read_sources[source["id"]] = {"id": source["id"], **result}

    def should_stop(self) -> bool:
        pending_reads = any(
            s["action"] == "read"
            for s in self.state["plan"][self.current_index + 1:]
        )
        return len(self.discovered) >= self.max_sources and not pending_reads

    def extractive_claims(self) -> list[dict]:
        wanted = tokens(self.state["task"])
        claims = []
        for sid, source in self.read_sources.items():
            paragraphs = [
                line.strip() for line in source["content"].splitlines()
                if line.strip() and not line.strip().startswith("=")
            ]
            sentences = []
            for paragraph in paragraphs:
                sentences.extend(re.split(r"(?<=[.!?])\s+", paragraph))
            candidates = []
            for index, sentence in enumerate(sentences):
                sentence = sentence.strip()
                if 25 <= len(sentence) <= 600:
                    score = len(wanted & tokens(sentence))
                    candidates.append((-score, index, sentence))
            selected = sorted(candidates)[:3]
            for _, _, sentence in sorted(selected, key=lambda x: x[1]):
                claims.append({"source_id": sid, "claim": sentence, "quote": sentence})
        return claims

    def valid_claim(self, item: object) -> bool:
        if not isinstance(item, dict):
            return False
        sid, claim, quote = item.get("source_id"), item.get("claim"), item.get("quote")
        if not all(isinstance(x, str) and x.strip() for x in (sid, claim, quote)):
            return False
        source = self.read_sources.get(sid)
        return bool(
            source and len(quote.strip()) >= 15
            and normalize(quote) in normalize(source["content"])
        )

    def group_extractive(self, claims: list[dict]) -> None:
        groups: dict[str, dict] = {}
        for claim in claims:
            key = normalize(claim["claim"])
            if key not in groups:
                groups[key] = {"claim": claim["claim"], "supports": [], "contradicts": []}
            groups[key]["supports"].append(claim)
        self.findings = list(groups.values())
        repeated = sum(1 for f in self.findings if len({c["source_id"] for c in f["supports"]}) > 1)
        domains = {domain(s["url"]) for s in self.read_sources.values()}
        self.comparison = (
            f"Прочитано источников: {len(self.read_sources)}. Разных доменов: {len(domains)}. "
            f"Дословно совпадающих утверждений из нескольких источников: {repeated}. "
            "Остальные утверждения дополняют картину. Автоматическое сравнение в этом режиме "
            "находит только дословные совпадения; смысловые противоречия нужно проверить вручную."
        )
        self.summary = (
            "Отчёт собран из цитат найденных источников. "
            + (self.findings[0]["claim"] if self.findings else "")
        )

    def finish_analysis(self) -> None:
        if not self.read_sources:
            self.state["errors"].append("Не найдено доступных источников по заданной теме.")
            return
        if not self.llm:
            self.group_extractive(self.extractive_claims())
            return

        self.log("   Извлечение и проверка фактов")
        try:
            data = self.llm.ask(
                self,
                'Этап: изучение источников. Извлеки до 3 важных утверждений из каждого источника. '
                'Верни JSON {"claims":[{"source_id":"S1","claim":"утверждение на русском",'
                '"quote":"дословная непрерывная цитата из источника"}]}. '
                "Цитата должна содержать не менее 15 символов и точно подтверждать утверждение.",
                {"topic": self.state["task"], "sources": list(self.read_sources.values())},
            )
        except ToolError as exc:
            self.error(f"{exc} Отчёт собран напрямую из цитат.")
            self.group_extractive(self.extractive_claims())
            return

        raw_claims = data.get("claims")
        if not isinstance(raw_claims, list):
            self.error("Модель не вернула список утверждений. Отчёт собран напрямую из цитат.")
            self.group_extractive(self.extractive_claims())
            return
        claims: dict[str, dict] = {}
        for item in raw_claims[:30]:
            if self.valid_claim(item):
                claims[f"C{len(claims) + 1}"] = {
                    "source_id": item["source_id"],
                    "claim": item["claim"].strip()[:1000],
                    "quote": item["quote"].strip(),
                }
            else:
                self.rejected += 1
        if not claims:
            self.error("Ни одно утверждение модели не прошло проверку цитат. Отчёт собран напрямую из цитат.")
            self.group_extractive(self.extractive_claims())
            return

        self.log("   Сравнение данных и поиск противоречий")
        try:
            data = self.llm.ask(
                self,
                'Этап: сравнение и проверка фактов. Объедини утверждения по смыслу. '
                'Верни JSON {"groups":[{"claim":"итоговое утверждение",'
                '"supports":["C1"],"contradicts":[]}],'
                '"comparison":"сравнение источников",'
                '"summary":"краткий вывод",'
                '"open_questions":["вопросы, на которые источники не ответили"]}. '
                "Используй только существующие идентификаторы C1, C2 и далее. "
                "Не добавляй факты, которых нет в утверждениях. "
                "В contradicts помещай только прямые противоречия.",
                {"topic": self.state["task"], "claims": claims},
            )
            groups = data.get("groups")
            if not isinstance(groups, list):
                raise ToolError("Модель не вернула результат сравнения.")
            findings = []
            used = set()
            for group in groups[:30]:
                if not isinstance(group, dict) or not isinstance(group.get("claim"), str):
                    continue
                supports = group.get("supports", [])
                contradicts = group.get("contradicts", [])
                if not isinstance(supports, list) or not isinstance(contradicts, list):
                    continue
                support_ids = [c for c in supports if isinstance(c, str) and c in claims]
                contra_ids = [c for c in contradicts if isinstance(c, str) and c in claims]
                if not support_ids or not group["claim"].strip():
                    continue
                used.update(support_ids + contra_ids)
                findings.append({
                    "claim": group["claim"].strip()[:1000],
                    "supports": [claims[c] for c in dict.fromkeys(support_ids)],
                    "contradicts": [claims[c] for c in dict.fromkeys(contra_ids)],
                })
            if not findings:
                raise ToolError("Результат сравнения не содержит проверяемых утверждений.")
            for cid, claim in claims.items():
                if cid not in used:
                    findings.append({"claim": claim["claim"], "supports": [claim], "contradicts": []})
            self.findings = findings
            self.comparison = str(data.get("comparison") or "Сравнение не предоставлено.")[:3000]
            self.summary = str(data.get("summary") or findings[0]["claim"])[:3000]
            questions = data.get("open_questions", [])
            if isinstance(questions, list):
                self.open_questions = [q[:500] for q in questions[:10] if isinstance(q, str)]
        except ToolError as exc:
            self.error(f"{exc} Сохранены отдельные проверенные цитаты.")
            self.group_extractive(list(claims.values()))

    def evidence(self, claims: list[dict]) -> str:
        return "; ".join(
            f"«{md(c['quote'])}» ({c['source_id']})" for c in claims
        )

    def final_response(self) -> str:
        # Если лимит сработал до анализа, сохраняем доступные цитаты.
        if not self.findings and self.read_sources and self.state["status"] == "partial":
            self.group_extractive(self.extractive_claims())
        if not self.findings:
            self.state["status"] = "failed"

        lines = [f"# Исследование: {md(self.state['task'])}", ""]
        if self.sources.provider == "demo":
            lines += [
                "> Демонстрационный режим. Использованы учебные тексты и условные ссылки example.org, "
                "example.net и example.com. Для реального исследования запустите режим live.",
                "",
            ]
        statuses = {
            "completed": "завершено",
            "partial": "завершено частично",
            "failed": "источники или факты не найдены",
        }
        lines += [
            f"**Статус:** {statuses.get(self.state['status'], self.state['status'])}",
            "",
            f"**Причина остановки:** {md(self.state['stop_reason'])}",
            "",
            "## Краткий вывод",
            "",
            md(self.summary) if self.summary else "Недостаточно данных для вывода. Попробуйте другую формулировку темы.",
            "",
            "## План поиска",
            "",
        ]
        for step in self.state["plan"]:
            if step["action"] == "search":
                lines.append(f"- {md(step['query'])}")
        lines += ["", "## Факты и проверка", ""]
        for index, finding in enumerate(self.findings, 1):
            supports = finding["supports"]
            # Одинаковые тексты и одинаковые домены не считаются независимыми.
            unique_domains = set()
            unique_texts = set()
            for claim in supports:
                source = self.read_sources[claim["source_id"]]
                content = normalize(source["content"])
                host = domain(source["url"])
                if content not in unique_texts and host not in unique_domains:
                    unique_domains.add(host)
                    unique_texts.add(content)
            if finding["contradicts"]:
                status = "есть противоречие"
            elif len(unique_domains) >= 2:
                status = "подтверждается источниками с разных доменов"
            else:
                status = "нужна проверка по независимому источнику"
            lines += [
                f"### {index}. {md(finding['claim'])}",
                "",
                f"**Проверка:** цитата найдена в источнике; {status}.",
                "",
                f"**Основание:** {self.evidence(supports)}",
                "",
            ]
            if finding["contradicts"]:
                lines += [f"**Противоречащие данные:** {self.evidence(finding['contradicts'])}", ""]
        if self.comparison:
            lines += ["## Сравнение источников", "", md(self.comparison), ""]
        lines += ["## Ограничения", ""]
        lines.append(
            "- Программа проверяет наличие цитат в прочитанных текстах. "
            "Соответствие вывода цитате и достоверность самого источника требуют проверки человеком."
        )
        if self.sources.provider == "wikipedia":
            lines.append("- Статьи Википедии относятся к одному домену и могут опираться на общие первоисточники.")
        if self.rejected:
            lines.append(f"- Исключено утверждений без подтверждающей цитаты: {self.rejected}.")
        for question in self.open_questions:
            lines.append(f"- Открытый вопрос: {md(question)}")
        for error in self.state["errors"]:
            lines.append(f"- {md(error)}")
        lines += ["", "## Источники", ""]
        if not self.read_sources:
            lines.append("Источники не найдены.")
        for sid, source in self.read_sources.items():
            lines.append(f"- **{sid}** — {link(source['title'], source['url'])}")
        return "\n".join(lines) + "\n"

    def save_memory(self, response: str) -> None:
        if self.state["status"] == "failed":
            return
        self.memory.save({
            "task": self.state["task"],
            "status": self.state["status"],
            "summary": self.summary[:1500],
            "sources": [s["url"] for s in self.read_sources.values()],
            "mode": "llm" if self.llm else self.sources.provider,
        })


def positive(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Укажите положительное целое число.")
    return number


def main() -> int:
    parser = argparse.ArgumentParser(description="Исследовательский AI-агент")
    parser.add_argument("topic", nargs="?", help="Тема исследования")
    parser.add_argument("--mode", choices=["demo", "web", "live"], default="demo",
                        help="demo: без сети; web: реальный поиск без LLM; live: поиск и LLM")
    parser.add_argument("--search", choices=["wikipedia", "tavily"], default="wikipedia")
    parser.add_argument("--lang", choices=["ru", "en"], default="ru")
    parser.add_argument("--output", type=Path, default=Path("output/report.md"))
    parser.add_argument("--memory", type=Path, help="Путь к файлу памяти")
    parser.add_argument("--no-memory", action="store_true", help="Не читать и не сохранять память")
    parser.add_argument("--max-steps", type=positive, default=18)
    parser.add_argument("--max-seconds", type=positive, default=180)
    args = parser.parse_args()

    topic = args.topic
    if topic is None:
        if args.mode == "demo":
            topic = "AI-агент"
        else:
            parser.error("укажите тему исследования")
    try:
        provider = "demo" if args.mode == "demo" else args.search
        sources = Sources(provider, args.lang)
        llm = LLM() if args.mode == "live" else None
        memory_path = None if args.no_memory else (
            args.memory or args.output.parent / f"memory-{args.mode}.json"
        )
        if memory_path and memory_path.resolve() == args.output.resolve():
            raise ValueError("Пути отчёта и памяти должны различаться.")
        agent = ResearchAgent(
            sources, Memory(memory_path), llm,
            Limits(max_steps=args.max_steps, max_seconds=args.max_seconds),
        )
        report = agent.run(topic)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
    except (ValueError, OSError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Работа прервана пользователем.", file=sys.stderr)
        return 130
    for warning in agent.memory.warnings:
        print(f"Предупреждение: {warning}", file=sys.stderr)
    print(f"Отчёт сохранён: {args.output}")
    return 1 if agent.state["status"] == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
