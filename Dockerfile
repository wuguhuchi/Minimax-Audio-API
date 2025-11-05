FROM python:3.12-slim

# 代理设置（放在最前面，确保所有后续操作都能使用代理）
# 使用构建参数，允许在构建时传入代理配置


# 设置工作目录
WORKDIR /app

# 安装系统依赖（包括 VNC 和 X11 相关）
RUN apt-get update && apt-get install -y \
    # 基础工具
    curl \
    wget \
    git \
    # X11 和 VNC 支持
    xvfb \
    x11vnc \
    fluxbox \
    # 浏览器依赖
    libgtk-3-0 \
    libgdk-pixbuf-2.0-0 \
    libgdk-pixbuf-xlib-2.0-0 \
    libxss1 \
    libasound2 \
    libxrandr2 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxkbcommon0 \
    libxshmfence1 \
    # 字体支持
    fonts-liberation \
    fonts-dejavu-core \
    # 清理
    && rm -rf /var/lib/apt/lists/*

# 安装 UV
RUN pip install --no-cache-dir uv

# 复制项目文件
COPY pyproject.toml uv.lock* ./

# 安装 Python 依赖
RUN uv sync --frozen

# 复制应用代码
COPY . .

# 创建必要的目录
RUN mkdir -p browser_profiles audio_output voice_uploads

# 设置环境变量
ENV DISPLAY=:99
ENV PYTHONUNBUFFERED=1

ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG http_proxy
ARG https_proxy
ARG NO_PROXY=localhost,127.0.0.1,0.0.0.0
ARG no_proxy=localhost,127.0.0.1,0.0.0.0

# 设置环境变量（如果构建参数有值则使用，否则为空）
ENV HTTP_PROXY=${HTTP_PROXY}
ENV HTTPS_PROXY=${HTTPS_PROXY}
ENV http_proxy=${http_proxy}
ENV https_proxy=${https_proxy}
ENV NO_PROXY=${NO_PROXY}
ENV no_proxy=${no_proxy}


# 预下载 Camoufox（在构建时下载，避免运行时下载）
# 参考: https://camoufox.com/python/installation/
# 使用 UV 运行，因为 camoufox 安装在虚拟环境中
RUN uv run python -m camoufox fetch

# 修复 Camoufox 缓存逻辑
# 创建持久化的缓存目录（可以挂载）
RUN mkdir -p /var/cache/camoufox && \
    # 创建符号链接，让 Camoufox 使用持久化的缓存目录
    mkdir -p /root/.cache && \
    ln -sf /var/cache/camoufox /root/.cache/camoufox

# 暴露端口
# 8000: API 服务
# 5900: VNC 服务
EXPOSE 8000 5900

# 启动脚本
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

ENTRYPOINT ["/docker-entrypoint.sh"]

