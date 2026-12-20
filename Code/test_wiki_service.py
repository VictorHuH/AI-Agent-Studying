"""知识库 HTTP 服务的不联网单元测试。"""
import importlib
import importlib.util
import unittest
import warnings
from types import SimpleNamespace
from unittest.mock import patch

import ask_wiki

# 当前 fastapi TestClient 对 httpx 迁移的上游提示，与本项目行为无关。
warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)
from fastapi.testclient import TestClient


class AskWikiTests(unittest.TestCase):
    def test_build_messages_includes_numbered_sources_and_question(self):
        """回归目标：流式与非流式必须共用带引用的同一套 messages。"""
        self.assertTrue(
            hasattr(ask_wiki, "build_messages"),
            "缺少共用 messages 构造函数",
        )
        hits = [
            (
                {
                    "file": "06-MCP.md",
                    "heading": "Host / Client / Server",
                    "text": "Host 是运行模型的应用。",
                },
                0.9,
            )
        ]

        messages = ask_wiki.build_messages("MCP 是什么？", hits)

        self.assertEqual(messages[1], {"role": "user", "content": "MCP 是什么？"})
        self.assertIn("[1] 出处：06-MCP.md · Host / Client / Server", messages[0]["content"])
        self.assertIn("Host 是运行模型的应用。", messages[0]["content"])


class AnswerStreamTests(unittest.TestCase):
    def test_yields_only_new_content_and_requests_model_stream(self):
        """回归目标：不能把完整答案伪装成流，也不能让空 chunk 中断生成。"""
        self.assertTrue(hasattr(ask_wiki, "answer_stream"), "缺少流式生成函数")

        def chunk(text):
            return SimpleNamespace(
                choices=[SimpleNamespace(delta=SimpleNamespace(content=text))]
            )

        chunks = [chunk("MCP"), chunk(None), SimpleNamespace(choices=[]), chunk(" 是协议")]
        completions = SimpleNamespace(create=None)
        calls = []

        def fake_create(**kwargs):
            calls.append(kwargs)
            return iter(chunks)

        completions.create = fake_create
        fake_client = SimpleNamespace(chat=SimpleNamespace(completions=completions))

        with patch.object(ask_wiki, "client", fake_client):
            pieces = list(ask_wiki.answer_stream("MCP 是什么？", []))

        self.assertEqual(pieces, ["MCP", " 是协议"])
        self.assertIs(calls[0]["stream"], True)
        self.assertEqual(calls[0]["messages"][1]["content"], "MCP 是什么？")


class WikiApiTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("wiki_api"), "缺少 FastAPI 服务文件")
        self.wiki_api = importlib.import_module("wiki_api")
        self.client = TestClient(self.wiki_api.app)

    def test_health_reports_service_is_alive(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_ask_returns_complete_rag_answer_as_json(self):
        with (
            patch.object(self.wiki_api, "retrieve", return_value=[]),
            patch.object(self.wiki_api, "answer", return_value="来自知识库的答案。"),
        ):
            response = self.client.post("/ask", json={"question": "MCP 是什么？"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"answer": "来自知识库的答案。"})

    def test_ask_rejects_missing_question_before_calling_rag(self):
        with (
            patch.object(self.wiki_api, "retrieve") as retrieve,
            patch.object(self.wiki_api, "answer") as answer,
        ):
            response = self.client.post("/ask", json={})

        self.assertEqual(response.status_code, 422)
        self.assertFalse(retrieve.called)
        self.assertFalse(answer.called)

    def test_stream_emits_incremental_sse_events_and_done_marker(self):
        with (
            patch.object(self.wiki_api, "retrieve", return_value=[]),
            patch.object(self.wiki_api, "answer_stream", return_value=iter(["MCP", " 是协议"]), create=True),
        ):
            response = self.client.post("/ask/stream", json={"question": "MCP 是什么？"})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
        self.assertEqual(
            response.text,
            'data: {"text": "MCP"}\n\n'
            'data: {"text": " 是协议"}\n\n'
            "data: [DONE]\n\n",
        )

    def test_stream_failure_becomes_generic_error_event(self):
        def broken_stream():
            yield "半截答案"
            raise RuntimeError("上游内部细节")

        with (
            patch.object(self.wiki_api, "retrieve", return_value=[]),
            patch.object(self.wiki_api, "answer_stream", return_value=broken_stream(), create=True),
            patch.object(self.wiki_api, "logger", create=True),
        ):
            response = self.client.post("/ask/stream", json={"question": "MCP 是什么？"})

        self.assertEqual(response.status_code, 200)
        self.assertIn('data: {"text": "半截答案"}\n\n', response.text)
        self.assertIn('data: {"error": "模型连接中断，请重试"}\n\n', response.text)
        self.assertTrue(response.text.endswith("data: [DONE]\n\n"))
        self.assertNotIn("上游内部细节", response.text)


if __name__ == "__main__":
    unittest.main()
