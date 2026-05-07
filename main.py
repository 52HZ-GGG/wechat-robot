"""微信聊天机器人 - 主入口"""

import sys
import asyncio
import threading
from pathlib import Path

from loguru import logger
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer, QObject, Signal

from src.config_manager import ConfigManager
from src.security import SecurityManager
from src.ai_engine import AIEngine
from src.style_manager import StyleManager
from src.wechat_bridge import WeChatBridge
from src.message_handler import MessageHandler
from src.gui.main_window import MainWindow
from src.web.app import app as web_app
from src.web.routes import init_routes
from src.web.websocket import broadcast

import uvicorn


class AsyncBridge(QObject):
    """Qt 线程与 asyncio 线程之间的桥梁"""
    _trigger = Signal(object)

    def __init__(self, loop: asyncio.AbstractEventLoop):
        super().__init__()
        self._loop = loop
        self._trigger.connect(self._execute)

    def call(self, coro_func):
        """传入一个返回协程的函数（不要传协程对象）"""
        self._trigger.emit(coro_func)

    def _execute(self, coro_func):
        try:
            coro = coro_func()
            task = asyncio.ensure_future(coro, loop=self._loop)
            task.add_done_callback(self._handle_task_error)
        except Exception as e:
            logger.error(f"异步任务创建失败: {e}")

    def _handle_task_error(self, task):
        if task.cancelled():
            return
        exc = task.exception()
        if exc:
            logger.error(f"异步任务异常: {exc}")


class ChatBot:
    """聊天机器人主控制器"""

    def __init__(self):
        self.config: ConfigManager | None = None
        self.security: SecurityManager | None = None
        self.ai: AIEngine | None = None
        self.style: StyleManager | None = None
        self.wechat: WeChatBridge | None = None
        self.handler: MessageHandler | None = None
        self.window: MainWindow | None = None
        self._async_bridge: AsyncBridge | None = None
        self._running = False
        self._recent_messages: list[dict] = []
        self._logs: list[dict] = []
        self._max_recent = 500

    def initialize(self, config_path: str = "config.yaml") -> bool:
        try:
            self.config = ConfigManager(config_path)
            password = self.config.get("security.password") or "default"
            self.config.load(password)

            log_cfg = self.config.get("logging", {})
            logger.remove()
            logger.add(sys.stderr, level=log_cfg.get("level", "INFO"))
            log_file = log_cfg.get("file", "./logs/chatbot.log")
            Path(log_file).parent.mkdir(parents=True, exist_ok=True)
            logger.add(
                log_file,
                level=log_cfg.get("level", "INFO"),
                rotation=log_cfg.get("rotation", "10 MB"),
                retention=log_cfg.get("retention", "7 days"),
            )

            sec_cfg = self.config.get("security", {})
            self.security = SecurityManager(
                rate_limit=sec_cfg.get("rate_limit", 20),
                circuit_breaker_threshold=sec_cfg.get("circuit_breaker_threshold", 5),
                circuit_breaker_timeout=sec_cfg.get("circuit_breaker_timeout", 300),
            )

            ai_cfg = self.config.get("ai", {})
            api_key = self.config.get_decrypted("ai.api_key_encrypted")
            if not api_key:
                api_key = ai_cfg.get("api_key", "")
                if api_key:
                    encrypted = self.config.encrypt_value(api_key)
                    self.config.set("ai.api_key_encrypted", encrypted)
                    self.config.save()

            self.ai = AIEngine(
                api_url=ai_cfg.get("api_url", ""),
                api_key=api_key,
                model=ai_cfg.get("model", "gpt-4"),
                max_tokens=ai_cfg.get("max_tokens", 500),
                temperature=ai_cfg.get("temperature", 0.7),
                timeout=ai_cfg.get("timeout", 30),
                max_retries=ai_cfg.get("max_retries", 3),
            )

            style_cfg = self.config.get("style", {})
            self.style = StyleManager(
                styles_dir="styles",
                custom_dir=style_cfg.get("custom_styles_dir", "styles/custom"),
            )
            self.style.load_all()
            self.style.set_active(style_cfg.get("active", "default"))

            wx_cfg = self.config.get("wechat", {})
            demo_mode = self.config.get("demo_mode", False)

            if demo_mode:
                from src.demo_bridge import DemoBridge
                self.wechat = DemoBridge(
                    target_groups=["Demo群"],
                    on_message=self._on_message,
                    reply_delay=1.0,
                )
                logger.info("已启用 Demo 模式（无需微信连接）")
            else:
                self.wechat = WeChatBridge(
                    target_groups=wx_cfg.get("target_groups", []),
                    on_message=self._on_message,
                    reply_delay=wx_cfg.get("reply_delay", 1.5),
                )

            self.handler = MessageHandler(
                wechat=self.wechat,
                ai_engine=self.ai,
                style_manager=self.style,
                security=self.security,
                max_queue_size=sec_cfg.get("max_queue_size", 100),
                on_event=self._on_event,
            )

            init_routes(self)
            logger.info("所有模块初始化完成")
            return True

        except Exception as e:
            logger.error(f"初始化失败: {e}")
            return False

    def set_async_bridge(self, bridge: AsyncBridge):
        self._async_bridge = bridge

    async def _on_message(self, message) -> None:
        self._add_recent_message({
            "direction": "in",
            "room": message.room_name,
            "sender": message.sender_name,
            "content": message.content,
        })
        await self.handler.enqueue(message)

    def _on_event(self, event: str, data: dict) -> None:
        self._add_log("INFO", f"{event}: {data}")
        try:
            loop = asyncio.get_event_loop()
            loop.call_soon_threadsafe(lambda: asyncio.ensure_future(broadcast(event, data)))
        except RuntimeError:
            pass

        # 通过信号安全地更新 GUI（跨线程）
        if self.window:
            self.window._gui_event.emit(event, data)

    def _add_recent_message(self, msg: dict) -> None:
        self._recent_messages.append(msg)
        if len(self._recent_messages) > self._max_recent:
            self._recent_messages = self._recent_messages[-self._max_recent // 2:]

    def _add_log(self, level: str, message: str) -> None:
        from datetime import datetime
        self._logs.append({"level": level, "message": message, "time": datetime.now().isoformat()})
        if len(self._logs) > self._max_recent:
            self._logs = self._logs[-self._max_recent // 2:]
        # 通过信号安全地更新日志（跨线程）
        if self.window:
            self.window._log_event.emit(level, message)

    def get_recent_messages(self, limit: int = 50) -> list:
        return self._recent_messages[-limit:]

    def get_logs(self, limit: int = 100) -> list:
        return self._logs[-limit:]

    async def start(self) -> None:
        if self._running:
            return

        # GUI 反馈：按钮显示"连接中..."
        if self.window:
            self.window.monitor_tab.start_btn.setEnabled(False)
            self.window.monitor_tab.start_btn.setText("连接中...")

        try:
            loop = asyncio.get_event_loop()
            connected = await self.wechat.connect()
            if not connected:
                logger.error("微信连接失败")
                if self.window:
                    self.window.monitor_tab.start_btn.setEnabled(True)
                    self.window.monitor_tab.start_btn.setText("启动机器人")
                return
            self.wechat.start_listening(loop)
            await self.handler.start()
            self._running = True
            logger.info("机器人已启动")
            if self.window:
                self.window.set_running_state(True)
        except Exception as e:
            logger.error(f"启动失败: {e}")
            if self.window:
                self.window.monitor_tab.start_btn.setEnabled(True)
                self.window.monitor_tab.start_btn.setText("启动机器人")

    async def stop(self) -> None:
        if not self._running:
            return
        await self.handler.stop()
        await self.wechat.disconnect()
        self._running = False
        logger.info("机器人已停止")
        if self.window:
            self.window.set_running_state(False)

    def _setup_gui(self) -> None:
        if not self.window or not self._async_bridge:
            return

        bridge = self._async_bridge

        self.window.start_requested.connect(lambda: bridge.call(self.start))
        self.window.stop_requested.connect(lambda: bridge.call(self.stop))
        self.window.style_change_requested.connect(self._change_style)
        self.window.api_test_requested.connect(lambda: bridge.call(self._test_api))
        self.window.config_save_requested.connect(self._save_config)

        if self.style:
            self.window.style_tab.update_styles(self.style.list_styles())

        self._status_timer = QTimer()
        self._status_timer.timeout.connect(self._update_gui_status)
        self._status_timer.start(2000)

    def _change_style(self, name: str) -> None:
        if self.style:
            self.style.set_active(name)
            self.window.style_tab.update_styles(self.style.list_styles())

    async def _test_api(self) -> None:
        if self.ai:
            success, msg = await self.ai.test_connection()
            if self.window:
                self.window.config_tab.test_btn.setText(f"{'成功' if success else '失败'}: {msg[:50]}")

    def _save_config(self) -> None:
        if self.config and self.window:
            cfg = self.window.config_tab
            self.config.set("ai.api_url", cfg.api_url.text())
            self.config.set("ai.model", cfg.model.text())
            self.config.set("ai.max_tokens", cfg.max_tokens.value())
            self.config.set("ai.temperature", cfg.temperature.value())
            self.config.set("wechat.reply_delay", cfg.reply_delay.value())
            groups = [g.strip() for g in cfg.target_groups.text().split(",") if g.strip()]
            self.config.set("wechat.target_groups", groups)
            self.config.save()
            logger.info("配置已保存")

    def _update_gui_status(self) -> None:
        if not self.window:
            return
        wx_status = self.wechat.status.value if self.wechat else "unknown"
        wx_color = {"connected": "#4CAF50", "connecting": "#FF9800", "error": "#F44336"}.get(wx_status, "#888")
        self.window.update_status("wechat", wx_status, wx_color)

        ai_ok = self.ai.is_available if self.ai else False
        self.window.update_status("ai", "可用" if ai_ok else "不可用", "#4CAF50" if ai_ok else "#F44336")

        q_size = self.handler._queue.qsize() if self.handler else 0
        self.window.update_status("queue", str(q_size), "#FF9800" if q_size > 10 else "#4CAF50")

        style_name = self.style.active_name if self.style else "--"
        self.window.update_status("style", style_name, "#2196F3")


def run_web_server(bot: ChatBot, host: str, port: int) -> None:
    uvicorn.run(web_app, host=host, port=port, log_level="warning")


def main():
    bot = ChatBot()

    if not bot.initialize():
        print("初始化失败，请检查配置文件")
        sys.exit(1)

    # 创建 Qt 应用
    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(True)

    # 创建 asyncio 事件循环（独立线程）
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    async_thread = threading.Thread(target=loop.run_forever, daemon=True)
    async_thread.start()

    # 创建 Qt-asyncio 桥梁
    bridge = AsyncBridge(loop)
    bot.set_async_bridge(bridge)

    # 创建 GUI
    window = MainWindow()
    bot.window = window
    bot._setup_gui()
    window.show()

    # 启动 Web 服务器
    web_cfg = bot.config.get("web", {})
    if web_cfg.get("enabled", True):
        host = web_cfg.get("host", "127.0.0.1")
        port = web_cfg.get("port", 8080)
        web_thread = threading.Thread(
            target=run_web_server,
            args=(bot, host, port),
            daemon=True,
        )
        web_thread.start()
        logger.info(f"Web 仪表盘已启动: http://{host}:{port}")

    # 运行 Qt 事件循环
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
