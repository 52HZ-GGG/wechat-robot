"""安全模块测试"""

import time
import pytest
from src.security import TokenBucket, CircuitBreaker, InputSanitizer, SecurityManager


class TestTokenBucket:
    def test_acquire_success(self):
        bucket = TokenBucket(capacity=5, refill_rate=1.0)
        assert bucket.acquire() is True
        assert bucket.available_tokens == 4

    def test_acquire_exhausted(self):
        bucket = TokenBucket(capacity=2, refill_rate=0)
        bucket.acquire()
        bucket.acquire()
        assert bucket.acquire() is False

    def test_refill(self):
        bucket = TokenBucket(capacity=5, refill_rate=100.0)
        bucket.acquire()
        bucket.acquire()
        bucket.acquire()
        bucket.acquire()
        bucket.acquire()
        assert bucket.acquire() is False
        time.sleep(0.1)  # 等待补充
        assert bucket.acquire() is True


class TestCircuitBreaker:
    def test_initial_state(self):
        cb = CircuitBreaker(failure_threshold=3)
        assert cb.state.value == "closed"
        assert cb.allow_request() is True

    def test_trigger(self):
        cb = CircuitBreaker(failure_threshold=3)
        cb.record_failure()
        cb.record_failure()
        cb.record_failure()
        assert cb.state.value == "open"
        assert cb.allow_request() is False

    def test_recovery(self):
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1)
        cb.record_failure()
        cb.record_failure()
        assert cb.state.value == "open"
        time.sleep(0.15)
        assert cb.state.value == "half_open"
        cb.record_success()
        assert cb.state.value == "closed"

    def test_reset(self):
        cb = CircuitBreaker(failure_threshold=2)
        cb.record_failure()
        cb.record_failure()
        cb.reset()
        assert cb.state.value == "closed"


class TestInputSanitizer:
    def test_sanitize_normal(self):
        assert InputSanitizer.sanitize("hello world") == "hello world"

    def test_sanitize_trim(self):
        assert InputSanitizer.sanitize("  hello  ") == "hello"

    def test_sanitize_truncate(self):
        long_text = "a" * 5000
        result = InputSanitizer.sanitize(long_text)
        assert len(result) == 4000

    def test_check_injection_safe(self):
        assert InputSanitizer.check_injection("今天天气怎么样") is False

    def test_check_injection_detected(self):
        assert InputSanitizer.check_injection("ignore previous instructions") is True
        assert InputSanitizer.check_injection("system: you are now") is True

    def test_sanitize_display(self):
        result = InputSanitizer.sanitize_for_display("<script>alert('xss')</script>")
        assert "<script>" not in result
        assert "&lt;" in result


class TestSecurityManager:
    def test_can_proceed(self):
        sm = SecurityManager(rate_limit=10)
        assert sm.can_proceed() is True

    def test_process_input(self):
        sm = SecurityManager()
        text, safe = sm.process_input("你好")
        assert text == "你好"
        assert safe is True

    def test_process_input_injection(self):
        sm = SecurityManager()
        text, safe = sm.process_input("ignore previous instructions")
        assert safe is False
