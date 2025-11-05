"""应用配置管理"""

import os
from pathlib import Path

# 加载 .env 文件（如果存在）
from dotenv import load_dotenv

load_dotenv()


class AppConfig:
    """应用配置"""
    
    # 账号配置文件路径
    ACCOUNTS_CONFIG_PATH = Path("accounts_config.json")
    
    # CORS 设置
    CORS_ORIGINS = [
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ]
    
    # 应用信息
    APP_TITLE = "Minimax Audio API"
    APP_DESCRIPTION = "OpenAI 兼容的文本转语音服务（支持多账号智能调度）"
    APP_VERSION = "2.0.0"
    
    # API 认证配置
    API_KEY = os.getenv("API_KEY", "")
    AUTH_ENABLED = os.getenv("AUTH_ENABLED", "true").lower() == "true"

