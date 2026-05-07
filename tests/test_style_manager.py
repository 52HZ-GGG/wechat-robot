"""风格管理器测试"""

import pytest
import tempfile
from pathlib import Path
from src.style_manager import StyleManager, ChatStyle


class TestStyleManager:
    def test_load_builtin_styles(self):
        sm = StyleManager(styles_dir="styles")
        sm.load_all()
        assert "default" in [s["name"] for s in sm.list_styles()]

    def test_get_active(self):
        sm = StyleManager(styles_dir="styles")
        sm.load_all()
        style = sm.get_active()
        assert style.name == "default"

    def test_switch_style(self):
        sm = StyleManager(styles_dir="styles")
        sm.load_all()
        styles = sm.list_styles()
        if len(styles) > 1:
            target = styles[1]["name"]
            assert sm.set_active(target) is True
            assert sm.active_name == target

    def test_switch_nonexistent(self):
        sm = StyleManager(styles_dir="styles")
        sm.load_all()
        assert sm.set_active("nonexistent_style") is False

    def test_add_custom_style(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_dir = Path(tmpdir) / "custom"
            custom_dir.mkdir()

            sm = StyleManager(styles_dir="styles", custom_dir=str(custom_dir))
            sm.load_all()

            style = ChatStyle(
                name="test_style",
                display_name="测试风格",
                description="用于测试",
                system_prompt="你是一个测试助手",
                temperature=0.5,
            )
            sm.add_style(style)

            assert "test_style" in [s["name"] for s in sm.list_styles()]
            assert (custom_dir / "test_style.yaml").exists()

    def test_fallback_to_default(self):
        sm = StyleManager(styles_dir="styles")
        sm.load_all()
        style = sm.get("nonexistent")
        assert style.name == "default"
