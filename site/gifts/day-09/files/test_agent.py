#!/usr/bin/env python3
"""Проверки агента без интернета: python3 -m unittest -v test_agent.py"""

import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from agent_template import Limits, Memory, RetryableError, ToolError
from research_agent import LLM, ResearchAgent, Sources


class FakeLLMHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        system = body["messages"][0]["content"]
        data = json.loads(body["messages"][1]["content"])
        if self.server.fail:
            self.send_response(401)
            self.end_headers()
            return
        if "Этап: планирование" in system:
            answer = {"queries": ["AI-агент"]}
        elif "Этап: изучение источников" in system:
            claims = []
            for source in data["sources"]:
                quote = source["content"].split(". ")[0].rstrip(".") + "."
                claims.append({"source_id": source["id"], "claim": quote, "quote": quote})
            claims.append({
                "source_id": "S1",
                "claim": "Выдуманное утверждение",
                "quote": "Такой цитаты в источнике никогда не было.",
            })
            answer = {"claims": claims}
        else:
            ids = list(data["claims"])
            answer = {
                "groups": [{"claim": "Агент планирует и выполняет действия.", 
                            "supports": ids[:2], "contradicts": []}],
                "comparison": "Источники дополняют друг друга.",
                "summary": "Тестовый итоговый вывод.",
                "open_questions": [],
            }
        payload = json.dumps({
            "choices": [{"message": {"content": json.dumps(answer, ensure_ascii=False)}}]
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "memory.json"

    def tearDown(self):
        self.temp.cleanup()

    def agent(self, **kwargs):
        return ResearchAgent(Sources("demo"), Memory(self.path), verbose=False, **kwargs)

    def test_demo_and_memory(self):
        agent = self.agent()
        report = agent.run("AI-агент")
        self.assertEqual(agent.state["status"], "completed")
        self.assertIn("https://example.org/demo/ai-agent-basics", report)
        self.assertEqual(len(Memory(self.path).items), 1)
        self.assertTrue(agent.previous_context())

    def test_no_results(self):
        agent = self.agent()
        report = agent.run("квантовая хромодинамика")
        self.assertEqual(agent.state["status"], "failed")
        self.assertIn("Источники не найдены.", report)
        self.assertFalse(self.path.exists())

    def test_limits_and_guardrails(self):
        agent = self.agent(limits=Limits(max_steps=2))
        report = agent.run("AI-агент")
        self.assertEqual(agent.state["status"], "partial")
        self.assertIn("Достигнут лимит шагов", report)
        with self.assertRaises(ToolError):
            agent.tool_execution("delete", {})
        with self.assertRaises(ToolError):
            agent.tool_execution("read", {"url": "https://example.org/unknown"})
        with self.assertRaises(ValueError):
            agent.run(" ")

    def test_retry(self):
        agent = self.agent()
        original = agent.tools["search"].handler
        calls = []

        def flaky(query):
            calls.append(query)
            if len(calls) == 1:
                raise RetryableError("временный сбой")
            return original(query)

        agent.tools["search"].handler = flaky
        agent.run("AI-агент")
        self.assertEqual(agent.state["status"], "completed")
        self.assertEqual(calls[0], calls[1])

    def test_corrupt_memory(self):
        self.path.write_text("{broken", encoding="utf-8")
        memory = Memory(self.path)
        self.assertEqual(memory.items, [])
        self.assertTrue(memory.warnings)

    def test_live_protocol_with_local_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeLLMHandler)
        server.fail = False
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        env = {
            "LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
            "LLM_MODEL": "test-model",
            "LLM_API_KEY": "",
            "OPENAI_API_KEY": "",
        }
        try:
            with patch.dict(os.environ, env):
                llm = LLM()
                agent = self.agent(llm=llm)
                report = agent.run("AI-агент")
                self.assertEqual(llm.calls, 3)
                self.assertEqual(agent.rejected, 1)
                self.assertIn("Тестовый итоговый вывод.", report)
                self.assertNotIn("Выдуманное утверждение", report)

                server.fail = True
                agent = self.agent(llm=LLM())
                report = agent.run("AI-агент")
                self.assertEqual(agent.state["status"], "partial")
                self.assertIn("HTTP 401", report)
                self.assertTrue(agent.findings)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
