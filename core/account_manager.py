"""账号管理器核心逻辑 - 管理多个账号并实现智能调度"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

from core.account import Account
from core.models import AccountConfig, AccountStatus

logger = logging.getLogger(__name__)


class AccountManager:
    """账号管理器 - 管理多个账号并实现智能调度"""
    
    def __init__(self, accounts: List[AccountConfig], headless: bool = True, config_path: Optional[Path] = None):
        self.accounts: Dict[str, Account] = {}
        self.headless = headless
        self.config_path = config_path
        
        # 初始化所有账号（包括 disabled 的）
        for config in accounts:
            self.accounts[config.account_id] = Account(config, headless=headless)
        
        logger.info(f"账号管理器已初始化，共 {len(self.accounts)} 个账号")
    
    async def initialize_all(self):
        """初始化所有账号"""
        tasks = [account.initialize() for account in self.accounts.values()]
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("所有账号已初始化")
        
        # 预加载所有账号的页面
        await self.preload_all_pages()
    
    async def preload_all_pages(self):
        """预加载所有账号的页面"""
        tasks = []
        for account in self.accounts.values():
            tasks.append(self._preload_account_page(account))
        
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("所有账号的页面已预加载")
    
    async def _preload_account_page(self, account: Account):
        """预加载单个账号的页面"""
        try:
            await account.get_page()
            logger.debug(f"账号 {account.config.account_id} 的页面已预加载")
        except Exception as e:
            logger.warning(f"账号 {account.config.account_id} 预加载页面时出错: {e}")
    
    async def check_all_credits(self, enabled_only: bool = False, logged_in_only: bool = False):
        """
        检查账号的点数
        
        Args:
            enabled_only: 如果为 True，只检查启用的账号；如果为 False，检查所有账号
            logged_in_only: 如果为 True，只检查已登录的账号（通过检查 is_available 状态）
        """
        if enabled_only:
            accounts_to_check = [acc for acc in self.accounts.values() if acc.config.enabled]
        else:
            accounts_to_check = list(self.accounts.values())
        
        # 如果只检查已登录的账号，过滤掉未登录的账号
        if logged_in_only:
            accounts_to_check = [acc for acc in accounts_to_check if acc._status.is_available]
        
        if not accounts_to_check:
            logger.info("没有需要检查点数的账号")
            return []
        
        tasks = [account.check_credits() for account in accounts_to_check]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        logger.info(f"账号点数检查完成（检查了 {len(accounts_to_check)} 个账号）")
        return results
    
    def select_best_account(self) -> Optional[Account]:
        """
        根据点数余量和优先级选择最佳账号
        
        策略：
        1. 只选择启用的账号
        2. 优先选择点数最多的账号
        3. 如果点数相同，选择优先级高的
        4. 只选择可用且点数 > 0 的账号
        
        Returns:
            最佳账号，如果没有可用账号返回 None
        """
        available_accounts = []
        skipped_accounts = []
        
        for account in self.accounts.values():
            # 只选择启用的账号
            if not account.config.enabled:
                skipped_accounts.append((account.config.account_id, "已停用"))
                continue
            
            status = account.get_status()
            
            # 检查账号是否可用
            if not status.is_available:
                skipped_accounts.append((account.config.account_id, f"未登录 (is_available=False)"))
                continue
            
            # 检查点数
            if status.credits is None:
                skipped_accounts.append((account.config.account_id, "点数未知"))
                continue
            
            if status.credits <= 0:
                skipped_accounts.append((account.config.account_id, f"点数不足 ({status.credits})"))
                continue
            
            # 账号可用，添加到候选列表
            available_accounts.append((account, status.credits, account.config.priority))
        
        # 记录跳过的账号信息（用于调试）
        if skipped_accounts:
            logger.debug(f"跳过的账号: {', '.join([f'{acc_id}({reason})' for acc_id, reason in skipped_accounts])}")
        
        if not available_accounts:
            logger.warning("没有可用的账号（所有账号点数不足、未登录或已停用）")
            return None
        
        # 排序：先按点数降序，再按优先级降序
        available_accounts.sort(key=lambda x: (x[1], x[2]), reverse=True)
        
        # 记录所有候选账号（用于调试）
        logger.debug(
            f"候选账号: {', '.join([f'{acc.config.account_id}({credits:,}, 优先级:{acc.config.priority})' for acc, credits, _ in available_accounts])}"
        )
        
        best_account = available_accounts[0][0]
        best_status = best_account.get_status()
        logger.info(
            f"选择账号: {best_account.config.account_id} ({best_account.config.name}), "
            f"剩余点数: {best_status.credits:,}, 优先级: {best_account.config.priority}"
        )
        
        return best_account
    
    def get_all_status(self) -> List[AccountStatus]:
        """获取所有账号的状态"""
        return [account.get_status() for account in self.accounts.values()]
    
    async def close_all(self):
        """关闭所有账号的浏览器上下文"""
        tasks = [account.close() for account in self.accounts.values()]
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("所有账号的浏览器已关闭")
    
    def get_account(self, account_id: str) -> Optional[Account]:
        """根据账号ID获取账号"""
        return self.accounts.get(account_id)
    
    def add_account(self, config: AccountConfig):
        """添加新账号"""
        if config.account_id in self.accounts:
            raise ValueError(f"账号 {config.account_id} 已存在")
        
        account = Account(config, headless=self.headless)
        self.accounts[config.account_id] = account
        logger.info(f"账号 {config.account_id} 已添加到管理器")
    
    def remove_account(self, account_id: str):
        """移除账号"""
        if account_id not in self.accounts:
            raise ValueError(f"账号 {account_id} 不存在")
        
        del self.accounts[account_id]
        logger.info(f"账号 {account_id} 已从管理器移除")
    
    def get_all_configs(self) -> List[AccountConfig]:
        """获取所有账号配置"""
        return [account.config for account in self.accounts.values()]
    
    async def save_config(self, config_path: Optional[Path] = None):
        """保存账号配置到文件"""
        if config_path is None:
            config_path = self.config_path or Path("accounts_config.json")
        
        configs = self.get_all_configs()
        config_data = {
            "accounts": [
                {
                    "account_id": config.account_id,
                    "name": config.name,
                    "user_data_dir": str(config.user_data_dir),
                    "enabled": config.enabled,
                    "priority": config.priority
                }
                for config in configs
            ]
        }
        
        try:
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)
            logger.info(f"账号配置已保存到: {config_path}")
        except Exception as e:
            logger.error(f"保存账号配置时出错: {e}", exc_info=True)
            raise

