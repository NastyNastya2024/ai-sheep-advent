#!/usr/bin/env python3
"""Универсальный шаблон AI-агента. Python 3.10+, только стандартная библиотека."""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


class StopAgent(Exception):
    """Достигнуто ограничение: агент завершает работу."""


class ToolError(Exception):
    """Ожидаемая ошибка инструмента или модели."""


@dataclass
class Limits:
    max_steps: int = 12
    max_tool_calls: int = 24
    max_seconds: float = 180
    max_retries: int = 1


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, type]
    handler: Callable[..., Any]

    def validate(self, args: dict) -> None:
        if not isinstance(args, dict):
            raise ToolError("Аргументы инструмента должны быть объектом.")
        if set(args) != set(self.parameters):
            raise ToolError(
                f"{self.name}: ожидаются аргументы {sorted(self.parameters)}."
            )
        for key, expected in self.parameters.items():
            value = args[key]
            if not isinstance(value, expected) or isinstance(value, bool):
                raise ToolError(f"{self.name}: неверный тип аргумента {key}.")
            if isinstance(value, str) and not value.strip():
                raise ToolError(f"{self.name}: пустой аргумент {key}.")


class Memory:
    """Долговременная память в локальном JSON-файле."""

    def __init__(self, path: Path | None, max_items: int = 10):
        self.path = path
        self.max_items = max_items
        self.warnings: list[str] = []
        self.items: list[dict] = []
        if path and path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(data, list) or not all(
                    isinstance(item, dict) for item in data
                ):
                    raise ValueError("неверная структура")
                self.items = data[-max_items:]
            except (OSError, ValueError) as exc:
                self.warnings.append(f"Память не прочитана: {exc}")

    def save(self, item: dict) -> None:
        self.items = (self.items + [item])[-self.max_items :]
        if not self.path:
            return
        temp_name = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as handle:
                temp_name = handle.name
                json.dump(self.items, handle, ensure_ascii=False, indent=2)
            os.replace(temp_name, self.path)
        except OSError as exc:
            self.warnings.append(f"Память не сохранена: {exc}")
            if temp_name and os.path.exists(temp_name):
                os.unlink(temp_name)


class Agent:
    """Восемь этапов. Переопределите нужные методы в своём агенте."""

    def __init__(self, instructions: str, tools: list[Tool], memory: Memory,
                 limits: Limits | None = None, verbose: bool = True):
        self.instructions = instructions
        self.tools = {tool.name: tool for tool in tools}
        self.memory = memory
        self.limits = limits or Limits()
        self.verbose = verbose
        self.state: dict = {}

    def log(self, message: str) -> None:
        if self.verbose:
            print(message, flush=True)

    def remaining(self) -> float:
        left = self.limits.max_seconds - (time.monotonic() - self.started)
        if left <= 0:
            raise StopAgent("Истекло максимальное время работы.")
        return left

    def error(self, message: str) -> None:
        self.state["errors"].append(message)
        self.log(f"  Ошибка: {message}")

    # 1. System Instructions
    def system_instructions(self) -> str:
        return self.instructions

    # 2. User Input
    def user_input(self, text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Введите непустую задачу.")
        text = text.strip()
        if len(text) > 300:
            raise ValueError("Задача длиннее 300 символов.")
        return text

    # 3. Task Planner
    def task_planner(self, task: str) -> list[dict]:
        return [{"action": "search", "query": task}]

    # 4. Tool Selection
    def tool_selection(self, step: dict) -> tuple[str, dict]:
        return step["action"], {"query": step["query"]}

    # 5. Tool Execution
    def tool_execution(self, name: str, args: dict) -> Any:
        if name not in self.tools:
            raise ToolError(f"Инструмент {name!r} не разрешён.")
        tool = self.tools[name]
        tool.validate(args)
        for attempt in range(self.limits.max_retries + 1):
            self.remaining()
            if self.state["tool_calls"] >= self.limits.max_tool_calls:
                raise StopAgent("Достигнут лимит вызовов инструментов.")
            self.state["tool_calls"] += 1
            try:
                return tool.handler(**args)
            except RetryableError as exc:
                if attempt >= self.limits.max_retries:
                    raise ToolError(str(exc)) from exc
                self.log(f"  Повтор {name}: {exc}")
                time.sleep(min(0.5 * (2 ** attempt), self.remaining()))
        raise ToolError("Инструмент не вернул результат.")

    # 6. Result Analysis
    def result_analysis(self, step: dict, result: Any) -> None:
        self.state["results"].append({"step": step, "result": result})

    def finish_analysis(self) -> None:
        """Дополнительный анализ после выполнения плана."""

    # 7. Memory
    def save_memory(self, response: str) -> None:
        self.memory.save({
            "task": self.state["task"],
            "status": self.state["status"],
            "summary": response[:1500],
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })

    # 8. Final Response
    def final_response(self) -> str:
        return json.dumps(self.state["results"], ensure_ascii=False, indent=2)

    def run(self, text: str) -> str:
        task = self.user_input(text)
        self.started = time.monotonic()
        self.state = {
            "task": task,
            "instructions": self.system_instructions(),
            "plan": [],
            "results": [],
            "errors": list(self.memory.warnings),
            "tool_calls": 0,
            "status": "running",
            "stop_reason": "",
        }
        self.log("1. System Instructions")
        self.log(f"2. User Input: {task}")
        try:
            self.log("3. Task Planner")
            self.state["plan"] = list(self.task_planner(task))
            index = 0
            while index < len(self.state["plan"]):
                self.remaining()
                if index >= self.limits.max_steps:
                    raise StopAgent("Достигнут лимит шагов плана.")
                step = self.state["plan"][index]
                self.current_index = index
                index += 1
                try:
                    name, args = self.tool_selection(step)
                    self.log(f"4–5. Tool Selection / Execution: {name} {args}")
                    result = self.tool_execution(name, args)
                    self.log("6. Result Analysis")
                    self.result_analysis(step, result)
                except ToolError as exc:
                    self.error(str(exc))
                if self.should_stop():
                    break
            self.remaining()
            self.finish_analysis()
            self.state["stop_reason"] = (
                "Достигнуто максимальное число источников."
                if index < len(self.state["plan"]) else "План выполнен."
            )
            self.state["status"] = "partial" if self.state["errors"] else "completed"
        except StopAgent as exc:
            self.state["status"] = "partial"
            self.state["stop_reason"] = str(exc)
            self.error(str(exc))
        response = self.final_response()
        self.log("7. Memory")
        self.save_memory(response)
        self.log("8. Final Response")
        return response

    def should_stop(self) -> bool:
        return False


class RetryableError(Exception):
    """Временная ошибка, после которой допустим повтор."""


def main() -> None:
    notes = {
        "заметки": "Ежедневная заметка фиксирует результат и следующий шаг.",
    }

    def search(query: str) -> str:
        return notes.get(query.lower(), "В локальных заметках нет данных по этому запросу.")

    agent = Agent(
        instructions="Отвечай только по локальным заметкам.",
        tools=[Tool("search", "Поиск по локальным заметкам", {"query": str}, search)],
        memory=Memory(None),
    )
    print(agent.run("заметки"))


if __name__ == "__main__":
    main()
