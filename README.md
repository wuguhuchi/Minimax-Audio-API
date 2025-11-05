# Minimax Audio API

使用 Camoufox 访问 Minimax 文本转语音服务的项目。支持多账号管理、智能调度、音色管理、模型选择等功能，提供 OpenAI 兼容的 API 接口和管理后台。

## 技术栈

- **Python 3.12+**
- **Camoufox**: 反检测浏览器自动化工具
- **UV**: 高性能 Python 包管理器
- **FastAPI**: 现代 Web 框架
- **Next.js**: 管理后台前端框架
- **Docker**: 容器化部署

## 项目结构

```
.
├── app/                 # 应用层
│   ├── __init__.py     # 应用工厂
│   ├── main.py         # 启动入口
│   └── config.py       # 配置管理
├── routes/             # 路由层
│   ├── speech.py       # 语音生成路由
│   ├── accounts.py     # 账号管理路由
│   ├── voices.py       # 音色管理路由
│   ├── models.py       # 模型管理路由
│   └── health.py       # 健康检查路由
├── providers/          # 数据提供层
│   └── account_provider.py
├── core/               # 核心业务逻辑
│   ├── models.py       # 数据模型
│   ├── account.py      # 账号管理
│   ├── account_manager.py  # 账号管理器
│   └── audio_generator.py  # 音频生成
├── utils/              # 工具函数
│   ├── logger.py       # 日志配置
│   ├── file_utils.py   # 文件操作
│   ├── config_loader.py    # 配置加载
│   ├── page_utils.py   # 页面检查工具
│   ├── auth.py         # API 认证
│   ├── cloudflare.py   # Cloudflare 验证处理
│   └── voice_config.py # 音色配置管理
├── admin/              # 管理后台（Next.js）
│   ├── app/            # Next.js App Router
│   ├── components/     # React 组件
│   └── lib/            # 工具库
├── main.py             # 原型程序（参考用，不修改）
├── test_api.py         # API 测试脚本
├── pyproject.toml      # 项目配置和依赖
└── README.md           # 项目说明文档
```

## 快速开始

### 1. 安装依赖

项目使用 UV 作为包管理器，依赖已自动安装。如果需要重新安装：

```bash
uv sync
```

### 2. 配置环境变量

复制环境变量示例文件并修改配置：

```bash
cp env.example .env
```

编辑 `.env` 文件，配置以下内容：
- **API_KEY**: API 认证密钥（必需）
- **代理设置**: 如果需要代理访问
- **VNC 配置**: Docker 部署时使用
- **其他配置**: 根据实际需求调整

详细配置说明见 [环境变量配置](#环境变量配置) 章节。

### 3. 配置账号

创建 `accounts_config.json` 文件，配置 Minimax 账号：

```json
[
  {
    "account_id": "account1",
    "name": "账号1",
    "user_data_dir": "browser_profiles/account1",
    "enabled": true,
    "priority": 1
  }
]
```

### 4. 首次登录

首次运行时，需要在浏览器中登录 Minimax 账号。登录状态会自动保存，后续无需重复登录。

## 运行项目

### 方式一：运行原型程序（main.py）

用于开发和调试，浏览器会打开并记录操作：

```bash
uv run python main.py
```

### 方式二：运行 API 服务

启动 OpenAI 兼容的 API 服务：

**无头模式（默认，不显示浏览器窗口）：**
```bash
uv run python -m app.main
# 或显式指定
uv run python -m app.main --headless
```

**有头模式（显示浏览器窗口，用于调试）：**
```bash
uv run python -m app.main --no-headless
```

**其他参数：**
```bash
# 指定主机和端口
uv run python -m app.main --host 127.0.0.1 --port 8080

# 指定配置文件
uv run python -m app.main --config accounts_config.json

# 查看所有参数
uv run python -m app.main --help
```

**使用 uvicorn 直接运行（需要先创建应用实例）：**
```bash
# 注意：uvicorn 需要指定应用实例，推荐使用 app.main 启动
uv run python -m app.main --host 0.0.0.0 --port 8000
```

服务启动后，可以通过以下方式调用：

**使用 curl（需要 API Key）：**
```bash
curl -X POST "http://localhost:8000/v1/audio/speech" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -d '{
    "model": "speech-2.6-turbo",
    "input": "你好，世界",
    "voice": "王丽冉",
    "response_format": "mp3"
  }' \
  --output speech.mp3
```

或者使用 X-API-Key Header：
```bash
curl -X POST "http://localhost:8000/v1/audio/speech" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "model": "speech-2.6-turbo",
    "input": "你好，世界",
    "voice": "王丽冉",
    "response_format": "mp3"
  }' \
  --output speech.mp3
```

**使用 Python：**
```python
import requests

response = requests.post(
    "http://localhost:8000/v1/audio/speech",
    headers={
        "Authorization": "Bearer YOUR_API_KEY"
    },
    json={
        "model": "speech-2.6-turbo",
        "input": "你好，世界",
        "voice": "王丽冉",
        "response_format": "mp3"
    }
)

with open("speech.mp3", "wb") as f:
    f.write(response.content)
```

**使用 OpenAI Python SDK（兼容）：**
```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="YOUR_API_KEY"  # 使用配置的 API Key
)

with client.audio.speech.create(
    model="speech-2.6-turbo",
    voice="王丽冉",
    input="你好，世界"
) as response:
    response.stream_to_file("speech.mp3")
```

### 方式三：使用测试脚本（test_api.py）

提供了一个便捷的测试脚本，支持多种测试模式：

```bash
# 运行测试脚本（需要先启动 API 服务）
uv run python test_api.py
```

测试脚本功能：
- ✅ 使用 OpenAI Python SDK 标准接口
- ✅ 健康检查测试
- ✅ 单个文本测试
- ✅ 批量测试（多个预设文本）
- ✅ 交互式测试（手动输入文本）
- ✅ 自定义文本测试
- ✅ 自动保存音频文件到 `audio_output/` 目录

**注意**: 测试脚本使用 OpenAI Python SDK，确保已安装 `openai` 包：
```bash
uv add openai
```

### 方式四：启动管理后台

项目提供了基于 Next.js 的管理后台，用于可视化管理和监控：

```bash
cd admin
npm install
npm run dev
```

管理后台默认运行在 `http://localhost:3000`，提供以下功能：
- 账号管理和监控
- 音色管理（上传、同步）
- 语音生成测试
- 账号点数查看

**注意**: 管理后台需要后端 API 服务运行在 `http://localhost:8000`（或配置的地址）。

## 功能说明

### 核心功能

- ✅ **多账号管理**
  - 支持配置多个 Minimax 账号
  - 智能调度：自动选择点数最多的账号
  - 账号状态监控：实时检查登录状态和点数余量
  - 账号优先级设置
  - 支持启用/禁用账号

- ✅ **智能调度**
  - 基于点数余量自动选择最佳账号
  - 支持手动指定账号
  - 自动跳过点数不足或未登录的账号

- ✅ **音色管理**
  - 上传自定义音色到 Minimax
  - 音色同步：自动同步音色到所有启用的账号
  - 本地配置管理：音色信息保存到本地，避免重复查询
  - 支持手动同步指定音色

- ✅ **模型管理**
  - 获取可用模型列表
  - 支持选择指定模型进行语音生成
  - 自动检测当前选择的模型

- ✅ **Cloudflare 验证处理**
  - 自动检测 Cloudflare Turnstile 验证
  - 等待验证完成后再执行操作
  - 确保自动化流程的稳定性

- ✅ **API 认证**
  - 支持 Bearer Token 认证
  - 支持 X-API-Key Header 认证
  - 可通过环境变量配置 API Key
  - 支持启用/禁用认证（开发环境）

### 技术特性

- ✅ **反指纹浏览器** - 使用 Camoufox 的反检测特性
  - 持久化上下文（自动保存 cookies 和会话状态）
  - 人性化鼠标移动（`humanize=True`）
  - 语言设置（`locale="zh-CN,en-US"`）
  - 禁用 COOP（允许跨域操作，如 Cloudflare Turnstile）
  - 操作系统指纹（`os="macos"`）
  
- ✅ **自动登录状态保存**
  - 使用持久化上下文自动保存和恢复所有浏览器状态
  - 包括 cookies、localStorage、sessionStorage 等所有内容
  - 每个账号独立的浏览器配置文件
  - 下次运行时自动恢复，无需重新登录

### 反指纹特性

根据 [Camoufox 官方文档](https://camoufox.com/python/usage/)，项目使用了以下反指纹特性：

- **持久化上下文** (`persistent_context=True`): 自动保存和恢复浏览器会话
- **人性化鼠标移动** (`humanize=True`): 模拟真实用户鼠标行为
- **语言设置** (`locale="zh-CN,en-US"`): 设置浏览器语言偏好
- **窗口大小** (`window=(1024, 768)`): 固定窗口尺寸
- **禁用 COOP** (`disable_coop=True`): 允许某些跨域操作
- **启用缓存** (`enable_cache=True`): 支持页面导航功能

## 使用说明

### 首次运行

1. 运行程序后，浏览器会自动打开并访问 Minimax 文本转语音页面
2. **首次使用时需要登录**：在浏览器中完成登录操作
3. 登录后，持久化上下文会自动保存所有浏览器状态（无需手动操作）
4. 在浏览器中手动进行操作（点击、输入、选择等）
5. 所有操作会被自动记录到 `operation_log.json` 文件中
6. 生成的音频文件会自动下载到 `audio_output/` 目录
7. 控制台会实时显示操作记录
8. 按 `Ctrl+C` 退出程序（浏览器会自动关闭）

### 后续运行

- **登录状态会自动恢复**：持久化上下文会自动恢复所有浏览器状态
- 无需重新登录，可以直接使用
- 所有操作仍然会被记录
- 生成的音频文件会自动下载

### 文件说明

- `browser_profiles/`: 浏览器持久化配置文件目录
  - 每个账号独立的浏览器配置文件（如 `account1/`, `account2/`）
  - 自动保存所有浏览器状态（cookies、localStorage、sessionStorage 等）
  - 由 Camoufox 的持久化上下文自动管理
- `accounts_config.json`: 账号配置文件
  - 存储所有账号的配置信息
  - 包括账号ID、名称、启用状态、优先级等
- `voices_config.json`: 音色配置文件
  - 存储所有已上传的音色信息
  - 包括音色名称、语言、性别、使用的账号等
- `audio_output/`: 自动下载的音频文件目录
- `voice_uploads/`: 音色上传临时文件目录

## 操作日志格式

操作日志保存在 `operation_log.json` 文件中，格式如下：

```json
[
  {
    "timestamp": "2024-01-01T12:00:00.000000",
    "type": "click",
    "details": {
      "tag": "BUTTON",
      "text": "生成语音",
      "id": "generate-btn",
      "className": "btn-primary"
    }
  }
]
```

## 后续扩展

基于记录的操作日志，可以在此基础上添加以下功能：

- 自动填写文本转语音表单
- 自动选择语音参数
- 自动提交请求并获取音频文件
- 保存生成的音频文件
- 批量处理文本转语音
- 自动化操作流程

## API 接口说明

所有 API 接口都需要认证（除非 `AUTH_ENABLED=false`），支持两种认证方式：
- `Authorization: Bearer <API_KEY>`
- `X-API-Key: <API_KEY>`

### 语音生成

#### POST /v1/audio/speech

OpenAI 兼容的文本转语音接口。

**请求参数：**
- `model` (string, 可选): 模型名称，默认为 "tts-1"。实际支持 Minimax 的模型名称，如 "speech-2.6-turbo"、"speech-2.6-hd" 等
- `input` (string, 必需): 要转换的文本（最大 5000 字符）
- `voice` (string, 可选): 音色名称，默认为 "alloy"。实际使用 Minimax 的自定义音色名称，如 "王丽冉"、"test" 等
- `response_format` (string, 可选): 音频格式，支持 "mp3", "opus", "aac", "flac"，默认为 "mp3"
- `speed` (float, 可选): 语速，默认为 1.0
- `account_id` (string, 可选): 指定使用的账号ID，如果不指定则自动选择最佳账号

**响应：**
- 返回音频流（Content-Type: audio/mpeg）
- Header 中包含 `X-Account-Id`，表示使用的账号ID

**示例：**
```bash
curl -X POST "http://localhost:8000/v1/audio/speech" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -d '{
    "model": "speech-2.6-turbo",
    "input": "Hello, world!",
    "voice": "王丽冉"
  }' \
  --output speech.mp3
```

### 模型管理

#### GET /v1/models

获取可用的模型列表。

**查询参数：**
- `account_id` (string, 可选): 指定使用的账号ID，如果不指定则自动选择

**响应：**
```json
{
  "message": "获取模型列表成功",
  "models": [
    {
      "id": "rc_select_2_list_0",
      "name": "speech-2.6-turbo",
      "image_url": "...",
      "description": "...",
      "tags": ["New"],
      "is_selected": true
    }
  ],
  "count": 5,
  "account_id": "account1"
}
```

### 账号管理

#### GET /accounts

获取所有账号列表及状态。

**响应：**
```json
{
  "accounts": [
    {
      "account_id": "account1",
      "name": "账号1",
      "enabled": true,
      "priority": 1,
      "credits": 1000,
      "is_available": true,
      "last_checked": "2024-01-01T12:00:00"
    }
  ]
}
```

#### POST /accounts/{account_id}/check-credits

检查指定账号的点数。

#### POST /accounts/check-all-credits

检查所有账号的点数。

#### POST /accounts/add

添加新账号。

**请求体：**
```json
{
  "account_id": "account2",
  "name": "账号2",
  "user_data_dir": "browser_profiles/account2",
  "enabled": true,
  "priority": 2
}
```

#### PUT /accounts/{account_id}

更新账号配置。

#### DELETE /accounts/{account_id}

删除账号。

### 音色管理

#### POST /voices/add

上传新音色。

**请求格式：** `multipart/form-data`

**参数：**
- `audio_file` (file, 必需): 音频文件
- `language` (string, 必需): 语言，如 "Chinese (Mandarin)", "English"
- `voice_name` (string, 必需): 音色名称
- `gender` (string, 必需): 性别，"Male" 或 "Female"
- `test_text` (string, 可选): 测试文本
- `description` (string, 可选): 描述
- `account_id` (string, 可选): 指定使用的账号ID

**响应：**
```json
{
  "message": "音色上传成功",
  "voice_name": "test",
  "account_id": "account1",
  "sync_results": [
    {
      "account_id": "account2",
      "success": true,
      "message": "同步成功"
    }
  ]
}
```

#### GET /voices

获取所有音色列表。

**响应：**
```json
{
  "voices": [
    {
      "name": "test",
      "language": "Chinese (Mandarin)",
      "gender": "Female",
      "account_ids": ["account1", "account2"]
    }
  ]
}
```

#### POST /voices/sync

手动同步音色到其他账号。

**请求体：**
```json
{
  "voice_name": "test",
  "account_id": "account2"
}
```

### 系统接口

#### GET /health

健康检查接口，返回服务状态。

#### GET /

根路径，返回 API 信息。

## 环境变量配置

项目使用 `.env` 文件管理配置。复制 `env.example` 为 `.env` 并修改相应配置：

```bash
cp env.example .env
```

### 主要配置项

- **API_KEY**: API 认证密钥（必需，建议使用强密码）
- **AUTH_ENABLED**: 是否启用认证（默认: true）
- **HTTP_PROXY / HTTPS_PROXY**: 代理设置（如果需要）
- **ENABLE_VNC**: 是否启用 VNC（Docker 部署时使用）
- **VNC_PASSWORD**: VNC 密码
- **HEADLESS_FLAG**: 浏览器模式（`--headless` 或空字符串）
- **NEXT_PUBLIC_API_URL**: 管理后台 API 地址

详细配置说明见 `env.example` 文件。

## Docker 部署

### 使用 Docker Compose（推荐）

Docker Compose 会同时启动后端 API 和管理后台。

1. **配置环境变量**：
```bash
cp env.example .env
# 编辑 .env 文件，配置 API_KEY 等
```

2. **构建并启动服务**：
```bash
docker-compose up -d
```

3. **查看日志**：
```bash
docker-compose logs -f
```

4. **访问服务**：
- 后端 API: `http://localhost:8000`
- 管理后台: `http://localhost:3000`
- VNC: `localhost:5900`（用于登录）

5. **停止服务**：
```bash
docker-compose down
```

### Docker 配置说明

- **端口映射**：
  - `8000`: API 服务端口
  - `3000`: 管理后台端口
  - `5900`: VNC 服务端口（用于远程访问浏览器进行登录）

- **环境变量**：
  - `ENABLE_VNC=true`: 启用 VNC 服务（默认启用）
  - `VNC_PASSWORD=minimax`: VNC 密码（默认: minimax）
  - `START_FLUXBOX=true`: 启动窗口管理器（默认启用）
  - `HEADLESS_FLAG`: 设置为空字符串表示有头模式，设置为 `--headless` 表示无头模式

- **数据持久化**：
  - `./browser_profiles`: 浏览器配置和登录状态（持久化，每个账号独立）
  - `./audio_output`: 生成的音频文件
  - `./voice_uploads`: 音色上传临时文件
  - `./accounts_config.json`: 账号配置文件
  - `./voices_config.json`: 音色配置文件
  - **注意**: Camoufox 缓存通过符号链接机制避免安装时的清理冲突
    - Dockerfile 中已配置符号链接：`/root/.cache/camoufox` -> `/var/cache/camoufox`
    - 首次启动会下载 Camoufox（需要几分钟），之后在同一容器运行时会复用缓存
    - 如果删除容器重建，需要重新下载（但浏览器配置和登录状态会保留）

### Docker 中使用 VNC 登录

1. **启动容器后，使用 VNC 客户端连接**：
   - 地址: `localhost:5900`
   - 密码: `minimax`（或您在环境变量中设置的密码）

2. **推荐的 VNC 客户端**：
   - macOS: [RealVNC Viewer](https://www.realvnc.com/download/viewer/)
   - Windows: [TightVNC](https://www.tightvnc.com/download.php)
   - Linux: `remmina` 或 `remmina` 插件

3. **登录流程**：
   - 连接 VNC 后，您会看到虚拟桌面
   - 浏览器会自动打开（有头模式）
   - 在浏览器中完成登录操作
   - 登录状态会自动保存到 `browser_profile` 目录
   - 下次启动容器时，登录状态会自动恢复

### 使用 Dockerfile 直接构建

```bash
# 构建镜像
docker build -t minimax-audio-api .

# 运行容器
docker run -d \
  --name minimax-audio-api \
  -p 8000:8000 \
  -p 5900:5900 \
  -v $(pwd)/browser_profile:/app/browser_profile \
  -v $(pwd)/audio_output:/app/audio_output \
  -e ENABLE_VNC=true \
  -e VNC_PASSWORD=minimax \
  -e HEADLESS_FLAG= \
  --shm-size=2g \
  minimax-audio-api
```

### 注意事项

- **首次登录**：需要在 VNC 中手动登录一次，之后登录状态会持久化保存
- **共享内存**：Docker 运行需要足够的共享内存（建议 2GB+）
- **网络**：确保容器可以访问外网（用于访问 Minimax 网站）

## 依赖项

### Python 依赖

- `camoufox>=0.4.11`: 反检测浏览器自动化库
- `fastapi>=0.121.0`: Web 框架
- `uvicorn>=0.38.0`: ASGI 服务器
- `requests>=2.32.5`: HTTP 客户端
- `python-dotenv>=1.0.0`: 环境变量管理
- `openai>=2.7.1`: OpenAI SDK（兼容接口）
- `python-multipart>=0.0.20`: 文件上传支持

### Node.js 依赖（管理后台）

- `next`: Next.js 框架
- `react`: React 库
- `shadcn/ui`: UI 组件库

## 常见问题

### 1. API 认证失败

确保在 `.env` 文件中配置了 `API_KEY`，并在请求头中正确传递：
- `Authorization: Bearer <API_KEY>` 或
- `X-API-Key: <API_KEY>`

### 2. 账号登录状态丢失

检查 `browser_profiles/` 目录是否存在，确保每个账号都有独立的配置文件。首次登录后，登录状态会自动保存。

### 3. Cloudflare 验证问题

项目已自动处理 Cloudflare Turnstile 验证。如果遇到验证问题，可以：
- 检查网络连接
- 尝试使用代理（在 `.env` 中配置）
- 等待验证完成（通常几秒钟）

### 4. 音色同步失败

确保：
- 目标账号已启用
- 目标账号已登录
- 音色名称正确
- 音频文件格式正确

### 5. Docker 容器无法启动

检查：
- 共享内存是否足够（建议 2GB+）
- 端口是否被占用
- 环境变量是否正确配置

## 许可证

本项目仅供学习和研究使用。

