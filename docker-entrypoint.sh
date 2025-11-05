#!/bin/bash
set -e

# 清理函数
cleanup() {
    echo "🛑 正在关闭服务..."
    kill $XVFB_PID 2>/dev/null || true
    kill $VNC_PID 2>/dev/null || true
    kill $FLUXBOX_PID 2>/dev/null || true
    exit 0
}

trap cleanup SIGTERM SIGINT

# 清理可能残留的 X11 锁文件
echo "🧹 清理 X11 锁文件..."
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99 2>/dev/null || true

# 启动 Xvfb（虚拟显示）
echo "🚀 启动 Xvfb (虚拟显示 :99)..."
# 检查 Xvfb 是否已在运行
if [ -f /tmp/.X99-lock ]; then
    echo "⚠️  Xvfb 可能已在运行，尝试清理后重新启动..."
    rm -f /tmp/.X99-lock 2>/dev/null || true
    sleep 1
fi

Xvfb :99 -screen 0 1024x768x24 -ac +extension GLX +render -noreset &
XVFB_PID=$!

# 等待 Xvfb 启动
sleep 2

# 如果启用 VNC，启动 VNC 服务器
if [ "${ENABLE_VNC:-true}" = "true" ]; then
    echo "🚀 启动 VNC 服务器..."
    echo "💡 VNC 密码: ${VNC_PASSWORD:-minimax}"
    echo "💡 VNC 访问: vnc://localhost:5900 (使用 VNC 客户端)"
    
    # 设置 VNC 密码
    mkdir -p /root/.vnc
    x11vnc -storepasswd "${VNC_PASSWORD:-minimax}" /root/.vnc/passwd 2>/dev/null || true
    
    # 启动 VNC 服务器
    x11vnc -display :99 -forever -shared -usepw -rfbport 5900 -bg -o /tmp/x11vnc.log
    VNC_PID=$!
    
    echo "✅ VNC 服务器已启动 (端口 5900)"
fi

# 启动窗口管理器（可选，用于更好的桌面体验）
if [ "${START_FLUXBOX:-true}" = "true" ]; then
    echo "🚀 启动窗口管理器 (Fluxbox)..."
    export DISPLAY=:99
    fluxbox &
    FLUXBOX_PID=$!
    sleep 1
    echo "✅ 窗口管理器已启动"
fi

# 确保配置文件存在（如果不存在则创建空文件，避免挂载时创建目录）
echo "📝 检查配置文件..."
# 检查 accounts_config.json
if [ ! -f /app/accounts_config.json ]; then
    # 如果是目录，删除它
    if [ -d /app/accounts_config.json ]; then
        echo "   - 删除 accounts_config.json 目录..."
        rm -rf /app/accounts_config.json
    fi
    echo "   - accounts_config.json 不存在，创建空文件..."
    echo '{"accounts": []}' > /app/accounts_config.json
fi
# 检查 voices_config.json
if [ ! -f /app/voices_config.json ]; then
    # 如果是目录，删除它
    if [ -d /app/voices_config.json ]; then
        echo "   - 删除 voices_config.json 目录..."
        rm -rf /app/voices_config.json
    fi
    echo "   - voices_config.json 不存在，创建空文件..."
    echo '{"voices": []}' > /app/voices_config.json
fi

# 显示服务信息
echo ""
echo "============================================================"
echo "✅ 所有服务已启动"
echo "============================================================"
echo "📡 API 服务: http://localhost:8000"
if [ "${ENABLE_VNC:-true}" = "true" ]; then
    echo "🖥️  VNC 服务: vnc://localhost:5900"
    echo "   - 密码: ${VNC_PASSWORD:-minimax}"
    echo "   - 使用 VNC 客户端连接进行登录操作"
fi
echo "📝 浏览器模式: ${HEADLESS_FLAG:-有头模式（显示窗口）}"
echo "============================================================"
echo ""

# 启动应用
echo "🚀 启动 Minimax Audio API..."
if [ -n "${HEADLESS_FLAG}" ]; then
    exec uv run python -m app.main --host 0.0.0.0 --port 8000 --headless
else
    exec uv run python -m app.main --host 0.0.0.0 --port 8000 --no-headless
fi

