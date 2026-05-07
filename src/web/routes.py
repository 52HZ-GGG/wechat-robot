"""REST API 路由"""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()

# 全局引用（由 main.py 注入）
_bot_ref = {}


def init_routes(bot):
    """初始化路由引用"""
    _bot_ref["bot"] = bot


class StyleRequest(BaseModel):
    name: str


class ConfigUpdate(BaseModel):
    key: str
    value: str


@router.get("/status")
async def get_status():
    """获取系统状态"""
    bot = _bot_ref.get("bot")
    if not bot:
        return {"error": "机器人未初始化"}

    return {
        "wechat": bot.wechat.status_info if bot.wechat else {},
        "ai": {
            "available": bot.ai.is_available if bot.ai else False,
            "usage": bot.ai.usage.summary if bot.ai else {},
        },
        "handler": bot.handler.status if bot.handler else {},
        "security": bot.security.status if bot.security else {},
        "style": bot.style.active_name if bot.style else "unknown",
    }


@router.get("/styles")
async def get_styles():
    """获取所有可用风格"""
    bot = _bot_ref.get("bot")
    if not bot or not bot.style:
        return {"styles": []}
    return {"styles": bot.style.list_styles()}


@router.post("/styles/active")
async def set_active_style(req: StyleRequest):
    """切换风格"""
    bot = _bot_ref.get("bot")
    if not bot or not bot.style:
        return {"error": "未初始化"}

    success = bot.style.set_active(req.name)
    if success and bot.config:
        bot.config.set("style.active", req.name)
        bot.config.save()
    return {"success": success, "active": bot.style.active_name}


@router.get("/messages")
async def get_messages(limit: int = 50):
    """获取最近消息"""
    bot = _bot_ref.get("bot")
    if not bot:
        return {"messages": []}
    return {"messages": bot.get_recent_messages(limit)}


@router.get("/logs")
async def get_logs(limit: int = 100):
    """获取日志"""
    bot = _bot_ref.get("bot")
    if not bot:
        return {"logs": []}
    return {"logs": bot.get_logs(limit)}


@router.post("/bot/start")
async def start_bot():
    """启动机器人"""
    bot = _bot_ref.get("bot")
    if not bot:
        return {"error": "未初始化"}
    await bot.start()
    return {"success": True}


@router.post("/bot/stop")
async def stop_bot():
    """停止机器人"""
    bot = _bot_ref.get("bot")
    if not bot:
        return {"error": "未初始化"}
    await bot.stop()
    return {"success": True}


@router.post("/ai/test")
async def test_ai():
    """测试 AI 连接"""
    bot = _bot_ref.get("bot")
    if not bot or not bot.ai:
        return {"error": "未初始化"}

    success, msg = await bot.ai.test_connection()
    return {"success": success, "message": msg}


@router.post("/context/clear")
async def clear_context():
    """清除聊天上下文"""
    bot = _bot_ref.get("bot")
    if not bot or not bot.handler:
        return {"error": "未初始化"}
    bot.handler.clear_context()
    return {"success": True}
