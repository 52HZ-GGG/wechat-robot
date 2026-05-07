# 微信群聊 AI 机器人

一个基于微信桌面客户端的群聊 AI 自动回复机器人。通过 UI Automation 技术连接微信，支持多种 AI 风格切换，提供桌面 GUI 和 Web 仪表盘双控制界面。

> **当前状态**: wxauto 暂不支持微信 4.x（微信 4.x 改用了新的 UI 框架）。项目提供 **Demo 模式**，可在没有微信连接的情况下测试完整的消息处理管线和 AI 回复功能。

## 功能特性

- **微信集成** — 通过 wxauto UI Automation 连接微信桌面客户端（需微信 3.9.x）
- **Demo 模式** — 无需微信连接，模拟消息收发，用于测试和演示
- **AI 对话** — 兼容所有 OpenAI 标准接口（OpenAI、DeepSeek、本地模型等）
- **多风格切换** — 内置 5 种聊天风格，支持自定义 YAML 风格文件
- **安全防护** — 令牌桶限流、熔断器、提示词注入检测、输入清洗
- **API Key 加密** — 首次运行自动加密存储，PBKDF2 + Fernet 加密
- **双控制界面** — PySide6 桌面 GUI（暗色主题）+ FastAPI Web 仪表盘（实时 WebSocket）
- **系统托盘** — 彩色状态图标，右键快捷操作

## 目录结构

```
wechat_chatbot/
├── main.py                      # 应用入口
├── config.example.yaml          # 配置模板
├── requirements.txt             # Python 依赖
│
├── src/
│   ├── ai_engine.py             # AI 引擎（OpenAI 兼容接口）
│   ├── config_manager.py        # 配置管理（YAML + Fernet 加密）
│   ├── demo_bridge.py           # Demo 模式（模拟消息收发）
│   ├── message_handler.py       # 消息处理管线
│   ├── security.py              # 安全模块（限流/熔断/注入检测）
│   ├── style_manager.py         # 风格管理器
│   ├── wechat_bridge.py         # 微信桥接（wxauto UI Automation）
│   │
│   ├── gui/                     # PySide6 桌面 GUI
│   │   ├── main_window.py       # 主窗口（4 标签页）
│   │   ├── widgets.py           # 自定义控件
│   │   └── tray_icon.py         # 系统托盘图标
│   │
│   └── web/                     # FastAPI Web 仪表盘
│       ├── app.py               # FastAPI 应用
│       ├── routes.py            # REST API 路由
│       ├── websocket.py         # WebSocket 实时推送
│       └── static/              # 前端静态文件
│
├── styles/                      # 聊天风格定义
│   ├── default.yaml             # 默认风格
│   ├── casual.yaml              # 轻松/日常
│   ├── professional.yaml        # 专业/技术
│   ├── humorous.yaml            # 幽默/段子手
│   ├── formal.yaml              # 正式/商务
│   └── custom/                  # 自定义风格目录
│
├── tests/                       # 单元测试
│   ├── test_security.py
│   ├── test_ai_engine.py
│   ├── test_style_manager.py
│   └── test_message_handler.py
│
└── logs/                        # 运行日志
```

## 快速开始

### 环境要求

- **操作系统**: Windows（wxauto 依赖 Windows UI Automation）
- **Python**: 3.10+
- **微信**: 已安装并登录微信桌面客户端，窗口保持可见

### 安装

```bash
# 克隆项目
git clone <repo-url>
cd wechat_chatbot

# 创建虚拟环境
python -m venv venv
.\venv\Scripts\Activate.ps1   # PowerShell
# 或
venv\Scripts\activate.bat     # CMD

# 安装依赖
pip install -r requirements.txt
```

### 配置

```bash
# 复制配置模板
copy config.example.yaml config.yaml
```

编辑 `config.yaml`，填入必要配置：

```yaml
# 微信配置
wechat:
  target_groups:           # 要监控的群聊名称（微信中显示的名称）
    - "我的测试群"

# AI 配置
ai:
  api_url: "https://api.openai.com/v1/chat/completions"  # OpenAI 兼容接口
  api_key: "sk-your-api-key"    # 首次运行后自动加密
  model: "gpt-4"                # 模型名称
```

**小米 MIMO 配置示例：**

```yaml
ai:
  api_url: "https://token-plan-cn.xiaomimimo.com/v1/chat/completions"
  api_key: "tp-你的密钥"
  model: "mimo-v2.5-pro"    # 必须全小写
```

> 可用模型：`mimo-v2.5-pro`、`mimo-v2.5`、`mimo-v2-pro`、`mimo-v2-omni` 等。通过 `GET /v1/models` 接口查询完整列表。注意模型名称必须**全小写**。

### 运行

1. 打开微信桌面客户端并登录
2. 保持微信窗口**可见**（不要最小化）
3. 运行机器人：

```bash
python main.py
```

4. 在 GUI 中点击 **"启动机器人"**
5. 状态栏显示 "connected" 即连接成功
6. 在目标群聊中发消息，机器人会自动回复

### Demo 模式（无需微信）

Demo 模式模拟微信消息收发，用于测试完整的消息处理管线、AI 回复、风格切换等功能，无需连接真实微信。

1. 编辑 `config.yaml`，启用 Demo 模式：

```yaml
demo_mode: true
```

2. 配置 AI 接口（正常填写，Demo 模式下 AI 调用是真实的）

3. 运行：

```bash
python main.py
```

4. 点击"启动机器人" → 状态立即变为 connected
5. 系统每 10-30 秒自动生成模拟群消息
6. AI 自动回复，可在 GUI 和 Web 仪表盘中实时查看
7. 切换风格后回复风格会变化

Demo 模式下所有功能都正常工作，只是消息来源是模拟的而非真实微信。

## 架构设计

### 核心流程

```
微信群消息
    │
    ▼
WeChatBridge (wxauto 轮询)
    │
    ▼
MessageHandler (异步队列)
    │
    ├─ 输入清洗 (InputSanitizer)
    ├─ 限流检查 (TokenBucket)
    ├─ 熔断检查 (CircuitBreaker)
    │
    ▼
StyleManager (获取当前风格)
    │
    ▼
AIEngine (调用 AI API)
    │
    ▼
WeChatBridge.send_text() → 微信回复
    │
    ▼
Event → GUI / Web 仪表盘实时更新
```

### 线程模型

```
主线程 (Qt 事件循环)
    │
    ├─ GUI 渲染 & 用户交互
    ├─ QTimer 定时状态更新 (2秒)
    │
    ├─── AsyncBridge (信号桥接) ───► asyncio 线程
    │                                   │
    │                                   ├─ MessageHandler 处理管线
    │                                   ├─ AIEngine API 调用
    │                                   └─ WebSocket 广播
    │
    └─── 微信轮询线程 (daemon)
              │
              └─ wxauto.GetListenMessage() 轮询 (1秒)
```

### 消息处理管线

每条消息经过以下处理阶段：

1. **消息接收** — WeChatBridge 轮询 wxauto，收到群消息后通过 `asyncio.run_coroutine_threadsafe` 转发到 asyncio 线程
2. **消息入队** — MessageHandler 将消息加入异步队列，同时进行消息 ID 去重
3. **输入清洗** — 截断超长文本（4000 字符）、移除控制字符
4. **注入检测** — 检查是否包含提示词注入模式（角色伪造、指令覆盖等）
5. **限流 & 熔断** — 令牌桶限流（默认 20 次/分钟）+ 连续失败熔断（5 次失败后暂停 300 秒）
6. **上下文构建** — 获取当前群聊的历史对话（最近 20 条）
7. **AI 调用** — 使用当前风格的 system_prompt 和 temperature 调用 AI API
8. **发送回复** — 通过 wxauto 发送回复到微信群，带可配置的延迟（模拟打字）
9. **事件广播** — 将消息收发事件推送到 GUI 和 Web 仪表盘

## 配置说明

### config.yaml 完整参数

```yaml
# Demo 模式（无需微信连接，模拟消息收发）
demo_mode: false

# 微信配置
wechat:
  target_groups:              # 监控的群聊名称列表（微信中显示的群聊名称）
    - "我的测试群"
  auto_reply: true            # 是否自动回复
  reply_delay: 1.5            # 回复延迟（秒），模拟人类打字

# AI 配置
ai:
  api_url: "https://api.example.com/v1/chat/completions"
  api_key: "sk-your-api-key"  # 首次运行时填写明文，程序会自动加密存储
  model: "gpt-4"
  max_tokens: 500             # 最大回复长度
  temperature: 0.7            # 创造性（0-2）
  timeout: 30                 # 请求超时（秒）
  max_retries: 3              # 最大重试次数（指数退避）

# 风格配置
style:
  active: "default"           # 当前激活的风格
  custom_styles_dir: "./styles/custom/"

# 安全配置
security:
  rate_limit: 20              # 每分钟最大 AI 调用次数
  circuit_breaker_threshold: 5    # 连续失败 N 次触发熔断
  circuit_breaker_timeout: 300    # 熔断恢复时间（秒）
  max_queue_size: 100         # 消息队列最大长度
  password: ""                # 加密密码（留空则使用机器码）

# Web 仪表盘
web:
  enabled: true
  host: "127.0.0.1"
  port: 8080

# 日志
logging:
  level: "INFO"               # DEBUG / INFO / WARNING / ERROR
  file: "./logs/chatbot.log"
  rotation: "10 MB"
  retention: "7 days"
```

### API Key 加密机制

首次运行时，程序会：
1. 读取 `config.yaml` 中的明文 `api_key`
2. 使用 PBKDF2-HMAC-SHA256（480,000 次迭代）从密码派生 Fernet 密钥
3. 加密 API Key 并存储为 `ai.api_key_encrypted`
4. 删除明文 `api_key`
5. 后续运行时从加密字段解密

## 聊天风格

内置 5 种风格，可在 GUI 或 Web 仪表盘中实时切换：

| 风格 | 温度 | 特点 | 适用场景 |
|------|------|------|----------|
| **默认** | 0.7 | 平衡、友好、简洁 | 日常群聊 |
| **轻松/日常** | 0.9 | 随意、亲切、网络用语 | 朋友闲聊 |
| **专业/技术** | 0.4 | 准确、专业、有深度 | 技术讨论群 |
| **幽默/段子手** | 1.0 | 风趣、搞笑、玩梗 | 活跃群氛围 |
| **正式/商务** | 0.5 | 礼貌、严谨、结构化 | 工作群 |

### 自定义风格

在 `styles/custom/` 目录下创建 YAML 文件：

```yaml
name: my_style
display_name: 我的风格
description: 自定义聊天风格
system_prompt: |
  你是一个...（定义 AI 的角色和行为）
temperature: 0.7
max_tokens: 300
examples:
  - user: "示例用户消息"
    assistant: "示例 AI 回复"
```

重启后自动加载，内置风格不可删除。

## 控制界面

### 桌面 GUI

PySide6 暗色主题窗口，包含 4 个标签页：

- **监控** — 状态面板（微信连接、AI 引擎、消息队列、当前风格）+ 消息流实时显示 + 启动/停止按钮
- **风格** — 风格选择器、描述预览、应用按钮
- **配置** — AI 参数表单、微信参数表单、测试 API 连接、保存配置
- **日志** — 彩色日志查看器（INFO 绿 / WARNING 橙 / ERROR 红）

支持 **Ctrl+Q** 退出，关闭窗口即退出程序。

### Web 仪表盘

浏览器访问 `http://127.0.0.1:8080`，暗色主题，包含：

- 状态卡片（微信连接、AI 引擎、当前风格、Token 用量）
- 实时消息流（WebSocket 推送，自动重连）
- 控制面板（风格切换、API 测试、上下文清除、安全状态）

### REST API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/status` | 系统状态 |
| GET | `/api/styles` | 可用风格列表 |
| POST | `/api/styles/active` | 切换风格 |
| GET | `/api/messages?limit=50` | 最近消息 |
| GET | `/api/logs?limit=100` | 最近日志 |
| POST | `/api/bot/start` | 启动机器人 |
| POST | `/api/bot/stop` | 停止机器人 |
| POST | `/api/ai/test` | 测试 AI 连接 |
| POST | `/api/context/clear` | 清除聊天上下文 |

WebSocket 端点: `ws://127.0.0.1:8080/ws`

## 安全机制

### 令牌桶限流

限制 AI API 调用频率，防止滥用。默认每分钟 20 次，令牌按速率自动补充。

### 熔断器

连续失败达到阈值（默认 5 次）后进入熔断状态，暂停所有 AI 调用。恢复超时（默认 300 秒）后进入半开状态，允许探测请求。

### 提示词注入检测

检测常见注入模式：
- 角色伪造（`system:`、`assistant:`、`user:`）
- 指令覆盖（`ignore previous instructions`、`忽略之前的指令`）
- 角色劫持（`you are now`、`你现在是`）

### 输入清洗

- 截断超长文本（4000 字符）
- 移除控制字符（保留换行和制表符）
- HTML 转义（防 XSS）

## 测试

```bash
# 运行所有测试
pytest tests/ -v

# 运行特定模块测试
pytest tests/test_security.py -v
```

## 依赖

| 包 | 用途 |
|----|------|
| `wxauto` | 微信桌面 UI Automation |
| `httpx` | 异步 HTTP 客户端 |
| `pyyaml` | YAML 配置解析 |
| `cryptography` | API Key 加密（Fernet） |
| `PySide6` | 桌面 GUI |
| `fastapi` + `uvicorn` | Web 仪表盘后端 |
| `websockets` | WebSocket 实时推送 |
| `loguru` | 结构化日志 |
| `pytest` | 单元测试 |

## 注意事项

- **wxauto 暂不支持微信 4.x**，需要微信 3.9.x 版本。wxauto 已从 PyPI 下架，需从 GitHub 安装：`pip install https://github.com/cluic/wxauto/archive/refs/heads/main.zip`
- 使用微信机器人有**封号风险**，建议用小号测试，控制消息频率
- wxauto 通过 Windows UI Automation 操作微信，需要微信窗口**保持可见**
- 微信窗口最小化或被遮挡可能导致消息收发异常
- `target_groups` 使用微信群聊的**显示名称**，需与微信中完全一致
- 回复延迟（`reply_delay`）模拟人类打字节奏，建议不低于 1 秒
- 无法连接微信时，可使用 **Demo 模式**测试完整功能

## License

MIT
