"""应用工厂和主应用入口"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

# 在导入其他模块之前加载 .env 文件
from dotenv import load_dotenv

# 加载 .env 文件（如果存在）
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import AppConfig
from core.account_manager import AccountManager
from providers.account_provider import set_account_manager
from routes import api_router
from utils.config_loader import create_default_accounts, load_accounts_from_config
from utils.logger import setup_logging

# 配置日志
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    account_manager: Optional[AccountManager] = None
    
    # 启动时初始化账号管理器
    try:
        # 从 provider 获取账号管理器
        from providers.account_provider import get_account_manager
        account_manager = get_account_manager()
        
        # 只初始化启用的账号
        enabled_accounts = [acc for acc in account_manager.accounts.values() if acc.config.enabled]
        if enabled_accounts:
            logger.info(f"初始化 {len(enabled_accounts)} 个启用的账号...")
            tasks = [acc.initialize() for acc in enabled_accounts]
            await asyncio.gather(*tasks, return_exceptions=True)
            
            # 预加载页面
            page_tasks = [acc.get_page() for acc in enabled_accounts]
            await asyncio.gather(*page_tasks, return_exceptions=True)
            
            # 先检查所有启用的账号的登录状态
            logger.info("检查所有启用的账号的登录状态...")
            
            async def check_login(account):
                """检查单个账号的登录状态"""
                try:
                    is_logged_in = await account.check_login_status()
                    if not is_logged_in:
                        logger.warning(f"账号 {account.config.account_id} ({account.config.name}) 未登录，跳过后续操作")
                        account._status.is_available = False
                        account._status.error_message = "未登录"
                    return is_logged_in
                except Exception as e:
                    logger.error(f"账号 {account.config.account_id} 检查登录状态时出错: {e}")
                    account._status.is_available = False
                    account._status.error_message = f"检查登录状态失败: {str(e)}"
                    return False
            
            login_check_tasks = [check_login(acc) for acc in enabled_accounts]
            
            login_results = await asyncio.gather(*login_check_tasks, return_exceptions=True)
            
            # 统计登录状态
            logged_in_count = sum(1 for result in login_results if result is True)
            not_logged_in_count = len(login_results) - logged_in_count
            logger.info(f"登录状态检查完成: {logged_in_count} 个账号已登录, {not_logged_in_count} 个账号未登录")
            
            # 只检查已登录账号的点数
            if logged_in_count > 0:
                logger.info("检查已登录账号的点数...")
                await account_manager.check_all_credits(enabled_only=True, logged_in_only=True)
            else:
                logger.warning("没有已登录的账号，跳过点数检查")
        
        logger.info("账号管理器初始化完成，服务就绪")
    except Exception as e:
        logger.error(f"初始化账号管理器时出错: {e}", exc_info=True)
    
    yield
    
    # 关闭时清理所有账号
    if account_manager:
        try:
            await account_manager.close_all()
            logger.info("所有账号已关闭")
        except Exception as e:
            logger.error(f"关闭账号管理器时出错: {e}", exc_info=True)


def create_app(headless: bool = True, config_path: Optional[Path] = None) -> FastAPI:
    """
    创建 FastAPI 应用实例
    
    Args:
        headless: 是否使用无头模式
        config_path: 账号配置文件路径
    
    Returns:
        FastAPI 应用实例
    """
    # 加载账号配置
    if config_path and config_path.exists():
        logger.info(f"从配置文件加载账号: {config_path}")
        accounts = load_accounts_from_config(config_path)
    else:
        logger.info("使用默认账号配置")
        accounts = create_default_accounts()
    
    if not accounts:
        logger.warning("没有配置任何账号，服务将无法正常工作")
    
    # 创建账号管理器
    account_manager = AccountManager(accounts, headless=headless, config_path=config_path)
    
    # 设置全局账号管理器（用于依赖注入）
    set_account_manager(account_manager)
    
    # 创建 FastAPI 应用
    app = FastAPI(
        title=AppConfig.APP_TITLE,
        description=AppConfig.APP_DESCRIPTION,
        version=AppConfig.APP_VERSION,
        lifespan=lifespan
    )
    
    # 配置 CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=AppConfig.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 注册路由
    app.include_router(api_router)
    
    return app
