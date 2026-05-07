"""消息处理管线：过滤→限流→风格路由→AI调用→回复发送"""

import asyncio
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Awaitable

from loguru import logger

from .wechat_bridge import WeChatMessage, WeChatBridge
from .ai_engine import AIEngine
from .style_manager import StyleManager
from .security import SecurityManager


@dataclass
class ConversationContext:
    """群聊上下文"""
    messages: list[dict] = field(default_factory=list)
    last_activity: float = 0.0

    def add(self, role: str, content: str, max_history: int = 20) -> None:
        self.messages.append({"role": role, "content": content})
        self.last_activity = time.time()
        # 保留最近 N 条
        if len(self.messages) > max_history:
            self.messages = self.messages[-max_history:]

    def clear(self) -> None:
        self.messages.clear()


class MessageHandler:
    """消息处理管线"""

    def __init__(
        self,
        wechat: WeChatBridge,
        ai_engine: AIEngine,
        style_manager: StyleManager,
        security: SecurityManager,
        max_queue_size: int = 100,
        on_event: Callable[[str, dict], None] | None = None,
    ):
        self.wechat = wechat
        self.ai = ai_engine
        self.style = style_manager
        self.security = security
        self.on_event = on_event

        self._queue: asyncio.Queue[WeChatMessage] = asyncio.Queue(maxsize=max_queue_size)
        self._contexts: dict[str, ConversationContext] = defaultdict(ConversationContext)
        self._processing = False
        self._task: asyncio.Task | None = None

        # 防重复：记录最近处理的消息ID
        self._recent_ids: set[str] = set()
        self._recent_max = 1000

    async def start(self) -> None:
        """启动消息处理"""
        self._processing = True
        self._task = asyncio.create_task(self._process_loop())
        logger.info("消息处理管线已启动")

    async def stop(self) -> None:
        """停止消息处理"""
        self._processing = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("消息处理管线已停止")

    async def enqueue(self, message: WeChatMessage) -> None:
        """将消息加入处理队列"""
        # 防重复
        if message.id in self._recent_ids:
            return

        try:
            self._queue.put_nowait(message)
            self._recent_ids.add(message.id)
            # 清理旧ID
            if len(self._recent_ids) > self._recent_max:
                self._recent_ids = set(list(self._recent_ids)[-self._recent_max // 2:])

            self._emit("message_received", {
                "room": message.room_name,
                "sender": message.sender_name,
                "content": message.content[:100],
            })
        except asyncio.QueueFull:
            logger.warning(f"消息队列已满，丢弃消息: {message.content[:50]}")
            self._emit("queue_full", {"dropped": message.content[:50]})

    async def _process_loop(self) -> None:
        """消息处理主循环"""
        while self._processing:
            try:
                message = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                await self._handle_message(message)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"消息处理异常: {e}")
                await asyncio.sleep(1)

    async def _handle_message(self, message: WeChatMessage) -> None:
        """处理单条消息"""
        # 1. 输入清洗
        sanitized, is_safe = self.security.process_input(message.content)
        if not is_safe:
            logger.warning(f"消息被安全过滤: {message.content[:50]}")
            self._emit("message_blocked", {"reason": "injection_detected"})
            return

        # 2. 检查限流和熔断
        if not self.security.can_proceed():
            logger.debug("安全模块阻止处理（限流/熔断）")
            self._emit("message_throttled", {})
            return

        # 3. 获取风格
        style = self.style.get_active()

        # 4. 构建上下文
        context = self._contexts[message.room_id]
        context.add("user", f"{message.sender_name}: {sanitized}")

        # 5. 调用 AI
        try:
            response = await self.ai.chat(
                messages=context.messages,
                system_prompt=style.system_prompt,
                temperature=style.temperature,
            )

            if response:
                # 6. 记录回复到上下文
                context.add("assistant", response)

                # 7. 发送回复
                success = await self.wechat.send_text(message.room_id, response)

                if success:
                    self.security.record_success()
                    self._emit("message_replied", {
                        "room": message.room_name,
                        "reply": response[:100],
                        "style": style.name,
                    })
                else:
                    self.security.record_failure()
            else:
                logger.warning("AI 返回空回复")
                self.security.record_failure()

        except Exception as e:
            logger.error(f"AI 调用失败: {e}")
            self.security.record_failure()
            self._emit("ai_error", {"error": str(e)})

    def clear_context(self, room_id: str | None = None) -> None:
        """清除聊天上下文"""
        if room_id:
            self._contexts[room_id].clear()
        else:
            self._contexts.clear()
        logger.info(f"上下文已清除: {room_id or '全部'}")

    def _emit(self, event: str, data: dict) -> None:
        """发送事件到 GUI/Web"""
        if self.on_event:
            try:
                self.on_event(event, data)
            except Exception as e:
                logger.error(f"事件回调失败: {e}")

    @property
    def status(self) -> dict:
        return {
            "queue_size": self._queue.qsize(),
            "active_contexts": len(self._contexts),
            "processing": self._processing,
        }
