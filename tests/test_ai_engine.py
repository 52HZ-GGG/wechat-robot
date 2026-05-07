"""AI 引擎测试"""

import pytest
from src.ai_engine import AIEngine, TokenUsage


class TestTokenUsage:
    def test_add(self):
        usage = TokenUsage()
        usage.add(100, 50)
        assert usage.total_tokens == 150
        assert usage.request_count == 1

    def test_summary(self):
        usage = TokenUsage()
        usage.add(100, 50)
        usage.add(200, 80)
        summary = usage.summary
        assert summary["total_tokens"] == 430
        assert summary["request_count"] == 2


class TestAIEngine:
    def test_init(self):
        engine = AIEngine(
            api_url="https://api.example.com/v1/chat/completions",
            api_key="test-key",
            model="gpt-4",
        )
        assert engine.model == "gpt-4"
        assert engine.is_available is True

    def test_set_unavailable(self):
        engine = AIEngine(
            api_url="https://api.example.com/v1/chat/completions",
            api_key="test-key",
        )
        engine.is_available = False
        assert engine.is_available is False
