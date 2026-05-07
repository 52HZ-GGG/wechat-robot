"""AI 引擎：异步 HTTP 客户端，支持 OpenAI 兼容格式"""

import asyncio
from dataclasses import dataclass, field
from typing import AsyncIterator

import httpx
from loguru import logger


@dataclass
class TokenUsage:
    """Token 用量统计"""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    request_count: int = 0

    def add(self, prompt: int, completion: int) -> None:
        self.prompt_tokens += prompt
        self.completion_tokens += completion
        self.total_tokens += prompt + completion
        self.request_count += 1

    @property
    def summary(self) -> dict:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "request_count": self.request_count,
        }


class AIEngine:
    """AI 引擎：支持 OpenAI 兼容 API"""

    def __init__(
        self,
        api_url: str,
        api_key: str,
        model: str = "gpt-4",
        max_tokens: int = 500,
        temperature: float = 0.7,
        timeout: float = 30,
        max_retries: int = 3,
    ):
        self.api_url = api_url
        self.api_key = api_key
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout
        self.max_retries = max_retries
        self.usage = TokenUsage()
        self._client: httpx.AsyncClient | None = None
        self._available = True

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout),
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                verify=False,
            )
        return self._client

    async def chat(
        self,
        messages: list[dict],
        system_prompt: str = "",
        temperature: float | None = None,
    ) -> str:
        """发送聊天请求，返回回复文本"""
        if not self._available:
            logger.warning("AI 引擎不可用")
            return ""

        # 构建完整消息列表
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        payload = {
            "model": self.model,
            "messages": full_messages,
            "max_tokens": self.max_tokens,
            "temperature": temperature if temperature is not None else self.temperature,
        }

        # 重试循环
        last_error = None
        for attempt in range(self.max_retries):
            try:
                client = await self._get_client()
                logger.debug(f"AI 请求: url={self.api_url}, model={self.model}, attempt={attempt + 1}")
                response = await client.post(self.api_url, json=payload)
                response.raise_for_status()

                data = response.json()
                content = data["choices"][0]["message"]["content"].strip()

                # 统计 token
                usage = data.get("usage", {})
                self.usage.add(
                    prompt=usage.get("prompt_tokens", 0),
                    completion=usage.get("completion_tokens", 0),
                )

                logger.debug(f"AI 回复成功 (attempt {attempt + 1})")
                return content

            except httpx.TimeoutException:
                last_error = f"请求超时 ({self.timeout}s)"
                logger.warning(f"AI 请求超时 (attempt {attempt + 1}/{self.max_retries})")
            except httpx.HTTPStatusError as e:
                last_error = f"HTTP {e.response.status_code}"
                logger.warning(f"AI 请求失败: {last_error} (attempt {attempt + 1}/{self.max_retries})")
                if e.response.status_code == 401:
                    logger.error("API Key 无效")
                    return ""
            except Exception as e:
                last_error = f"{type(e).__name__}: {e}" if str(e) else type(e).__name__
                logger.warning(f"AI 请求异常: {last_error} (attempt {attempt + 1}/{self.max_retries})")

            # 指数退避
            if attempt < self.max_retries - 1:
                wait = 2 ** attempt
                await asyncio.sleep(wait)

        logger.error(f"AI 请求最终失败: {last_error}")
        return ""

    async def chat_stream(
        self,
        messages: list[dict],
        system_prompt: str = "",
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        """流式聊天请求，逐块返回"""
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        payload = {
            "model": self.model,
            "messages": full_messages,
            "max_tokens": self.max_tokens,
            "temperature": temperature if temperature is not None else self.temperature,
            "stream": True,
        }

        try:
            client = await self._get_client()
            async with client.stream("POST", self.api_url, json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        import json
                        data = json.loads(data_str)
                        delta = data["choices"][0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
        except Exception as e:
            logger.error(f"流式请求失败: {e}")

    async def test_connection(self) -> tuple[bool, str]:
        """测试 API 连接"""
        try:
            response = await self.chat(
                messages=[{"role": "user", "content": "Hi, respond with 'OK' only."}],
            )
            if response:
                return True, f"连接成功: {response[:50]}"
            return False, "未收到回复"
        except Exception as e:
            return False, f"连接失败: {e}"

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    @property
    def is_available(self) -> bool:
        return self._available

    @is_available.setter
    def is_available(self, value: bool) -> None:
        self._available = value
        logger.info(f"AI 引擎 {'可用' if value else '不可用'}")
