"""应用启动入口"""

import argparse
import logging
from pathlib import Path

# 在导入其他模块之前加载 .env 文件
from dotenv import load_dotenv

# 加载 .env 文件（如果存在）
load_dotenv()

import uvicorn

from app import create_app
from app.config import AppConfig
from utils.logger import setup_logging

# 配置日志
setup_logging()
logger = logging.getLogger(__name__)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Minimax Audio API 服务（多账号版本）")
    parser.add_argument(
        "--headless",
        action="store_true",
        default=True,
        help="使用无头模式（不显示浏览器窗口，默认）"
    )
    parser.add_argument(
        "--no-headless",
        dest="headless",
        action="store_false",
        help="使用有头模式（显示浏览器窗口）"
    )
    parser.add_argument(
        "--config",
        type=str,
        default=str(AppConfig.ACCOUNTS_CONFIG_PATH),
        help=f"账号配置文件路径（默认: {AppConfig.ACCOUNTS_CONFIG_PATH}）"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="监听的主机地址（默认: 0.0.0.0）"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="监听端口（默认: 8000）"
    )
    
    args = parser.parse_args()
    
    # 创建应用实例
    config_path = Path(args.config) if args.config else None
    app_instance = create_app(headless=args.headless, config_path=config_path)
    
    # 显示启动信息
    mode = "无头模式" if args.headless else "有头模式"
    logger.info("=" * 60)
    logger.info(f"启动 Minimax Audio API 服务（多账号版本）")
    logger.info(f"   模式: {mode}")
    logger.info(f"   地址: http://{args.host}:{args.port}")
    logger.info(f"   配置文件: {config_path or '默认配置'}")
    logger.info("=" * 60)
    
    # 启动服务
    uvicorn.run(app_instance, host=args.host, port=args.port)


if __name__ == "__main__":
    main()

