"""微信桥接模块：通过 wxauto (UI Automation) 连接微信桌面客户端"""

import asyncio
import subprocess
import time
import threading
from typing import Callable, Awaitable
from dataclasses import dataclass
from enum import Enum

from loguru import logger


class ConnectionStatus(Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


@dataclass
class WeChatMessage:
    """微信消息"""
    id: str                     # 消息ID
    sender: str                 # 发送者显示名
    sender_name: str            # 发送者昵称
    room_id: str                # 群聊名称（用作唯一标识）
    room_name: str              # 群聊名称
    content: str                # 消息内容
    type: int                   # 消息类型（1=文本）
    timestamp: float            # 时间戳
    is_group: bool              # 是否群消息
    is_at_me: bool              # 是否@我


class WeChatBridge:
    """微信桥接器：通过 UI Automation 监听群消息、发送回复"""

    def __init__(
        self,
        target_groups: list[str],
        on_message: Callable[[WeChatMessage], Awaitable[None]] | None = None,
        reply_delay: float = 1.5,
    ):
        self.target_groups = target_groups
        self.on_message = on_message
        self.reply_delay = reply_delay
        self._wx = None
        self._status = ConnectionStatus.DISCONNECTED
        self._running = False
        self._poll_thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    @property
    def status(self) -> ConnectionStatus:
        return self._status

    @property
    def is_connected(self) -> bool:
        return self._status == ConnectionStatus.CONNECTED

    async def connect(self) -> bool:
        """连接微信（需要微信已登录且窗口可见）"""
        try:
            self._status = ConnectionStatus.CONNECTING
            logger.info("正在通过 UI Automation 连接微信...")

            # 前置检查：微信进程是否存在
            try:
                result = subprocess.run(
                    ["tasklist", "/FI", "IMAGENAME eq WeChat.exe"],
                    capture_output=True, text=True, timeout=5,
                )
                if "WeChat.exe" not in result.stdout:
                    logger.error("未检测到微信进程，请先打开并登录微信桌面客户端")
                    self._status = ConnectionStatus.ERROR
                    return False
            except Exception:
                pass  # 检查失败不阻止连接

            try:
                from wxauto import WeChat
            except ImportError:
                logger.error("wxauto 未安装，请运行: pip install wxauto")
                self._status = ConnectionStatus.ERROR
                return False

            # WeChat() 是同步阻塞调用，在线程池中执行避免阻塞 asyncio
            loop = asyncio.get_event_loop()
            self._wx = await loop.run_in_executor(None, WeChat)
            self._status = ConnectionStatus.CONNECTED
            logger.info("微信连接成功")
            return True

        except Exception as e:
            error_msg = str(e)
            if "SetWindowPos" in error_msg or "窗口" in error_msg or "1400" in error_msg:
                logger.error("微信连接失败: 找不到微信窗口。请确保微信已打开、已登录、且窗口未最小化")
            else:
                logger.error(f"微信连接失败: {e}")
            self._status = ConnectionStatus.ERROR
            return False

    def start_listening(self, loop: asyncio.AbstractEventLoop) -> None:
        """启动消息监听（轮询模式）"""
        if not self._wx or self._status != ConnectionStatus.CONNECTED:
            logger.error("微信未连接，无法启动监听")
            return

        self._running = True
        self._loop = loop

        # 注册监听的群聊
        for group in self.target_groups:
            try:
                self._wx.AddListenChat(who=group)
                logger.info(f"已注册监听群聊: {group}")
            except Exception as e:
                logger.warning(f"注册监听群聊失败 [{group}]: {e}")

        # 启动轮询线程
        self._poll_thread = threading.Thread(
            target=self._poll_loop,
            daemon=True,
            name="wechat-poller",
        )
        self._poll_thread.start()
        logger.info("消息监听已启动（轮询模式）")

    def _poll_loop(self) -> None:
        """消息轮询循环（运行在独立线程）"""
        while self._running and self._wx:
            try:
                msgs = self._wx.GetListenMessage()
                if msgs:
                    for chat, messages in msgs.items():
                        chat_name = getattr(chat, "name", str(chat))
                        for msg in messages:
                            if msg.type == "friend":
                                self._handle_message(chat_name, msg)
            except Exception as e:
                if self._running:
                    logger.error(f"消息轮询异常: {e}")
                    time.sleep(2)
            time.sleep(1)

    def _handle_message(self, chat_name: str, msg) -> None:
        """处理单条消息"""
        try:
            content = msg.content if isinstance(msg.content, str) else str(msg.content)

            message = WeChatMessage(
                id=getattr(msg, "id", None) or str(time.time()),
                sender=getattr(msg, "sender", "") or "",
                sender_name=getattr(msg, "sender", "") or "",
                room_id=chat_name,
                room_name=chat_name,
                content=content,
                type=1,
                timestamp=time.time(),
                is_group=True,
                is_at_me=getattr(msg, "is_at", False),
            )

            logger.info(f"[{chat_name}] {message.sender}: {content[:50]}...")

            if self.on_message and self._loop:
                asyncio.run_coroutine_threadsafe(
                    self.on_message(message), self._loop
                )

        except Exception as e:
            logger.error(f"消息处理异常: {e}")

    async def send_text(self, room_name: str, content: str) -> bool:
        """发送文本消息到群聊"""
        if not self._wx or self._status != ConnectionStatus.CONNECTED:
            logger.error("微信未连接，无法发送消息")
            return False

        try:
            if self.reply_delay > 0:
                await asyncio.sleep(self.reply_delay)

            self._wx.SendMsg(content, who=room_name)
            logger.info(f"消息已发送到 [{room_name}]: {content[:50]}...")
            return True
        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            return False

    async def disconnect(self) -> None:
        """断开微信连接"""
        self._running = False
        if self._wx:
            for group in self.target_groups:
                try:
                    self._wx.RemoveListenChat(who=group)
                except Exception:
                    pass
        self._status = ConnectionStatus.DISCONNECTED
        logger.info("微信连接已断开")

    @property
    def status_info(self) -> dict:
        return {
            "status": self._status.value,
            "target_groups": self.target_groups,
        }
