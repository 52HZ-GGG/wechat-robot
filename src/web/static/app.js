/* 仪表盘前端逻辑 */

const API = '/api';
let ws = null;
let reconnectTimer = null;
let statusTimer = null;
let heartbeatTimer = null;

// === WebSocket ===
function connectWS() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
        return;
    }

    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${protocol}//${location.host}/ws`);

    ws.onopen = () => {
        setWSStatus('connected');
    };

    ws.onclose = () => {
        ws = null;
        setWSStatus('disconnected');
        scheduleReconnect();
    };

    ws.onerror = () => {
        setWSStatus('disconnected');
    };

    ws.onmessage = (e) => {
        try {
            const msg = JSON.parse(e.data);
            handleEvent(msg.event, msg.data, msg.time);
        } catch (err) {
            console.error('Parse error:', err);
        }
    };
}

function scheduleReconnect() {
    if (reconnectTimer) return;
    reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        connectWS();
    }, 3000);
}

function disconnect() {
    // 清除所有定时器
    if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null; }
    if (statusTimer) { clearInterval(statusTimer); statusTimer = null; }
    if (heartbeatTimer) { clearInterval(heartbeatTimer); heartbeatTimer = null; }

    // 关闭 WebSocket
    if (ws) {
        ws.onclose = null;
        ws.onerror = null;
        try { ws.close(1000); } catch (e) {}
        ws = null;
    }
}

function setWSStatus(status) {
    const dot = document.getElementById('ws-status');
    if (dot) dot.className = 'status-dot ' + status;
}

// === Event Handlers ===
function handleEvent(event, data, time) {
    const timeStr = time ? new Date(time).toLocaleTimeString() : '';

    switch (event) {
        case 'message_received':
            addFeedItem('in', timeStr, `[${data.room}] ${data.sender}: ${data.content}`);
            break;
        case 'message_replied':
            addFeedItem('out', timeStr, `[${data.room}] 回复: ${data.reply}`);
            break;
        case 'message_blocked':
            addFeedItem('event', timeStr, `消息被安全过滤: ${data.reason}`);
            break;
        case 'message_throttled':
            addFeedItem('event', timeStr, '消息被限流');
            break;
        case 'ai_error':
            addFeedItem('event', timeStr, `AI 错误: ${data.error}`);
            break;
        case 'queue_full':
            addFeedItem('event', timeStr, '队列已满，消息被丢弃');
            break;
        case 'status_update':
            updateStats(data);
            break;
        case 'pong':
        case 'heartbeat':
            break;
        default:
            addFeedItem('event', timeStr, `${event}: ${JSON.stringify(data)}`);
    }
}

function addFeedItem(type, time, text) {
    const feed = document.getElementById('message-feed');
    if (!feed) return;
    const div = document.createElement('div');
    div.className = 'feed-item';
    div.innerHTML = `<span class="feed-time">${time}</span><span class="feed-${type}">${escapeHtml(text)}</span>`;
    feed.appendChild(div);

    while (feed.children.length > 200) {
        feed.removeChild(feed.firstChild);
    }
    feed.scrollTop = feed.scrollHeight;
}

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// === API Calls ===
async function fetchJSON(url, options = {}) {
    try {
        const res = await fetch(API + url, {
            headers: { 'Content-Type': 'application/json' },
            ...options,
        });
        return await res.json();
    } catch (err) {
        console.error('API error:', err);
        return null;
    }
}

async function loadStatus() {
    const data = await fetchJSON('/status');
    if (!data) return;
    updateStats(data);
}

function updateStats(data) {
    if (data.wechat) {
        const el = document.getElementById('stat-wechat');
        if (el) el.textContent = data.wechat.status === 'connected' ? '已连接' : '未连接';
    }
    if (data.ai) {
        const el = document.getElementById('stat-ai');
        if (el) el.textContent = data.ai.available ? '可用' : '不可用';
        if (data.ai.usage) {
            const el2 = document.getElementById('stat-tokens');
            if (el2) el2.textContent = data.ai.usage.total_tokens?.toLocaleString() || '0';
        }
    }
    if (data.style) {
        const el = document.getElementById('stat-style');
        if (el) el.textContent = data.style;
    }
    if (data.security) {
        const el1 = document.getElementById('sec-circuit');
        const el2 = document.getElementById('sec-tokens');
        if (el1) el1.textContent = data.security.circuit_state || '--';
        if (el2) el2.textContent = data.security.available_tokens ?? '--';
    }
}

async function loadStyles() {
    const data = await fetchJSON('/styles');
    if (!data) return;

    const select = document.getElementById('style-select');
    if (!select) return;
    select.innerHTML = '';
    data.styles.forEach(s => {
        const opt = document.createElement('option');
        opt.value = s.name;
        opt.textContent = `${s.display_name} - ${s.description}`;
        if (s.active) opt.selected = true;
        select.appendChild(opt);
    });
}

// === Button Handlers ===
document.getElementById('btn-start').addEventListener('click', async () => {
    await fetchJSON('/bot/start', { method: 'POST' });
    setTimeout(loadStatus, 1000);
});

document.getElementById('btn-stop').addEventListener('click', async () => {
    await fetchJSON('/bot/stop', { method: 'POST' });
    setTimeout(loadStatus, 1000);
});

document.getElementById('btn-apply-style').addEventListener('click', async () => {
    const name = document.getElementById('style-select').value;
    await fetchJSON('/styles/active', {
        method: 'POST',
        body: JSON.stringify({ name }),
    });
    setTimeout(loadStatus, 500);
});

document.getElementById('btn-test-api').addEventListener('click', async () => {
    const result = document.getElementById('test-result');
    result.textContent = '测试中...';
    const data = await fetchJSON('/ai/test', { method: 'POST' });
    result.textContent = data ? (data.success ? `成功: ${data.message}` : `失败: ${data.message}`) : '请求失败';
});

document.getElementById('btn-clear-ctx').addEventListener('click', async () => {
    await fetchJSON('/context/clear', { method: 'POST' });
    addFeedItem('event', new Date().toLocaleTimeString(), '聊天上下文已清除');
});

// === Init ===
document.addEventListener('DOMContentLoaded', () => {
    connectWS();
    loadStatus();
    loadStyles();

    statusTimer = setInterval(loadStatus, 10000);

    heartbeatTimer = setInterval(() => {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
        }
    }, 30000);
});

// 页面关闭时清理
window.addEventListener('beforeunload', disconnect);
