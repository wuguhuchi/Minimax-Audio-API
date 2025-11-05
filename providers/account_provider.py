"""账号数据提供层 - 封装账号管理器的访问，提供依赖注入支持"""

from typing import Optional

from core.account_manager import AccountManager


# 全局账号管理器实例（将在应用启动时初始化）
_account_manager: Optional[AccountManager] = None


def set_account_manager(manager: AccountManager):
    """设置全局账号管理器实例"""
    global _account_manager
    _account_manager = manager


def get_account_manager() -> AccountManager:
    """
    获取账号管理器实例（用于依赖注入）
    
    Raises:
        RuntimeError: 如果账号管理器未初始化
    """
    if _account_manager is None:
        raise RuntimeError("账号管理器未初始化")
    return _account_manager

