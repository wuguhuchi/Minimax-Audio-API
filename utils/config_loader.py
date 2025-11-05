"""配置加载工具"""

import json
import logging
from pathlib import Path
from typing import List

from core.models import AccountConfig

logger = logging.getLogger(__name__)


def load_accounts_from_config(config_path: Path) -> List[AccountConfig]:
    """
    从配置文件加载账号配置
    
    Args:
        config_path: 配置文件路径
    
    Returns:
        账号配置列表
    """
    if not config_path.exists():
        logger.warning(f"配置文件不存在: {config_path}")
        return []
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        accounts = []
        for account_data in data.get("accounts", []):
            config = AccountConfig(
                account_id=account_data["account_id"],
                name=account_data["name"],
                user_data_dir=Path(account_data["user_data_dir"]),
                enabled=account_data.get("enabled", True),
                priority=account_data.get("priority", 0)
            )
            accounts.append(config)
        
        logger.info(f"从配置文件加载了 {len(accounts)} 个账号")
        return accounts
        
    except Exception as e:
        logger.error(f"加载账号配置时出错: {e}", exc_info=True)
        return []


def create_default_accounts(base_dir: Path = Path("browser_profiles")) -> List[AccountConfig]:
    """
    创建默认账号配置（用于测试或开发）
    
    Args:
        base_dir: 浏览器配置文件的基础目录
    
    Returns:
        默认账号配置列表
    """
    accounts = [
        AccountConfig(
            account_id="account1",
            name="账号1",
            user_data_dir=base_dir / "account1",
            enabled=True,
            priority=0
        ),
        AccountConfig(
            account_id="account2",
            name="账号2",
            user_data_dir=base_dir / "account2",
            enabled=False,
            priority=0
        )
    ]
    
    logger.info(f"创建了 {len(accounts)} 个默认账号配置")
    return accounts

