"""消息处理管线测试"""

import pytest
from src.message_handler import ConversationContext


class TestConversationContext:
    def test_add_message(self):
        ctx = ConversationContext()
        ctx.add("user", "你好")
        assert len(ctx.messages) == 1
        assert ctx.messages[0]["content"] == "你好"

    def test_max_history(self):
        ctx = ConversationContext()
        for i in range(30):
            ctx.add("user", f"msg{i}")
        assert len(ctx.messages) == 20  # 默认 max_history=20

    def test_clear(self):
        ctx = ConversationContext()
        ctx.add("user", "你好")
        ctx.clear()
        assert len(ctx.messages) == 0
