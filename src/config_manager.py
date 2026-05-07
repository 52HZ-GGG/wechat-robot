"""配置管理模块：YAML 读写 + Fernet 加密敏感字段"""

import os
from pathlib import Path
from typing import Any

import yaml
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
from loguru import logger

DEFAULT_CONFIG = {
    "wechat": {
        "target_groups": [],
        "auto_reply": True,
        "reply_delay": 1.5,
    },
    "ai": {
        "api_url": "https://api.example.com/v1/chat/completions",
        "api_key_encrypted": "",
        "model": "gpt-4",
        "max_tokens": 500,
        "temperature": 0.7,
        "timeout": 30,
        "max_retries": 3,
    },
    "style": {
        "active": "default",
        "custom_styles_dir": "./styles/custom/",
    },
    "security": {
        "rate_limit": 20,
        "circuit_breaker_threshold": 5,
        "circuit_breaker_timeout": 300,
        "max_queue_size": 100,
    },
    "web": {
        "enabled": True,
        "host": "127.0.0.1",
        "port": 8080,
    },
    "logging": {
        "level": "INFO",
        "file": "./logs/chatbot.log",
        "rotation": "10 MB",
        "retention": "7 days",
    },
}

ENCRYPTED_FIELDS = {"ai.api_key_encrypted"}


def _derive_key(password: str, salt: bytes) -> bytes:
    """从用户密码派生 Fernet 密钥"""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=480000,
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))


class ConfigManager:
    """配置管理器，支持 YAML 读写和敏感字段加密"""

    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = Path(config_path)
        self._config: dict = {}
        self._fernet: Fernet | None = None
        self._salt: bytes = b"wechat_chatbot_salt_v1"  # 固定 salt，生产环境应随机

    def load(self, password: str | None = None) -> dict:
        """加载配置文件，如果不存在则创建默认配置"""
        if password:
            self._fernet = Fernet(_derive_key(password, self._salt))

        if not self.config_path.exists():
            logger.warning(f"配置文件 {self.config_path} 不存在，使用默认配置")
            self._config = self._deep_copy(DEFAULT_CONFIG)
            return self._config

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f) or {}
            self._config = self._merge(DEFAULT_CONFIG, loaded)
            logger.info(f"配置文件加载成功: {self.config_path}")
        except Exception as e:
            logger.error(f"配置文件加载失败: {e}，使用默认配置")
            self._config = self._deep_copy(DEFAULT_CONFIG)

        return self._config

    def save(self) -> None:
        """保存配置到文件"""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                yaml.dump(self._config, f, allow_unicode=True, default_flow_style=False)
            logger.info(f"配置已保存: {self.config_path}")
        except Exception as e:
            logger.error(f"配置保存失败: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值，支持点号分隔的嵌套键"""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        """设置配置值，支持点号分隔的嵌套键"""
        keys = key.split(".")
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value

    def encrypt_value(self, plaintext: str) -> str:
        """加密字符串值"""
        if not self._fernet:
            raise RuntimeError("未初始化加密模块，请提供密码")
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt_value(self, encrypted: str) -> str:
        """解密字符串值"""
        if not self._fernet:
            raise RuntimeError("未初始化加密模块，请提供密码")
        if not encrypted:
            return ""
        try:
            return self._fernet.decrypt(encrypted.encode()).decode()
        except Exception as e:
            logger.error(f"解密失败: {e}")
            return ""

    def get_decrypted(self, key: str) -> str:
        """获取并解密配置值"""
        encrypted = self.get(key, "")
        return self.decrypt_value(encrypted) if encrypted else ""

    @property
    def config(self) -> dict:
        return self._config

    @staticmethod
    def _deep_copy(d: dict) -> dict:
        """简单深拷贝"""
        result = {}
        for k, v in d.items():
            if isinstance(v, dict):
                result[k] = ConfigManager._deep_copy(v)
            elif isinstance(v, list):
                result[k] = list(v)
            else:
                result[k] = v
        return result

    @staticmethod
    def _merge(default: dict, override: dict) -> dict:
        """递归合并配置，override 覆盖 default"""
        result = ConfigManager._deep_copy(default)
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = ConfigManager._merge(result[key], value)
            else:
                result[key] = value
        return result
