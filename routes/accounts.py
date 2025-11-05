"""账号管理路由"""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from core.account_manager import AccountManager
from core.models import AccountConfig, AddAccountRequest, UpdateAccountRequest
from providers.account_provider import get_account_manager
from utils.auth import verify_api_key_dependency

logger = logging.getLogger(__name__)

router = APIRouter()

# 账号配置文件路径（从配置中获取，这里暂时硬编码）
ACCOUNTS_CONFIG_PATH = Path("accounts_config.json")


@router.get("/accounts")
async def get_accounts(
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """获取所有账号的状态"""
    statuses = account_manager.get_all_status()
    
    # 获取账号配置信息
    accounts_data = []
    for status in statuses:
        account = account_manager.get_account(status.account_id)
        accounts_data.append({
            "account_id": status.account_id,
            "name": status.name,
            "credits": status.credits,
            "is_available": status.is_available,
            "enabled": account.config.enabled if account else False,
            "priority": account.config.priority if account else 0,
            "last_checked": status.last_checked.isoformat() if status.last_checked else None,
            "error_message": status.error_message
        })
    
    return {
        "accounts": accounts_data
    }


@router.post("/accounts/{account_id}/check-credits")
async def check_account_credits(
    account_id: str,
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """检查指定账号的点数"""
    account = account_manager.get_account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail=f"账号 {account_id} 不存在")
    
    credits = await account.check_credits()
    status = account.get_status()
    
    return {
        "account_id": account_id,
        "credits": credits,
        "is_available": status.is_available,
        "error_message": status.error_message
    }


@router.post("/accounts/check-all-credits")
async def check_all_credits(
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """检查所有账号的点数"""
    await account_manager.check_all_credits()
    statuses = account_manager.get_all_status()
    
    return {
        "accounts": [
            {
                "account_id": status.account_id,
                "name": status.name,
                "credits": status.credits,
                "is_available": status.is_available,
                "last_checked": status.last_checked.isoformat() if status.last_checked else None,
                "error_message": status.error_message
            }
            for status in statuses
        ]
    }


@router.post("/accounts/add")
async def add_account(
    request: AddAccountRequest,
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """添加新账号"""
    # 检查账号是否已存在
    if account_manager.get_account(request.account_id):
        raise HTTPException(status_code=400, detail=f"账号 {request.account_id} 已存在")
    
    # 创建账号配置
    config = AccountConfig(
        account_id=request.account_id,
        name=request.name,
        user_data_dir=Path(request.user_data_dir),
        enabled=request.enabled,
        priority=request.priority
    )
    
    # 添加到账号管理器
    account_manager.add_account(config)
    
    # 如果启用，初始化账号
    if request.enabled:
        account = account_manager.get_account(request.account_id)
        if account:
            await account.initialize()
            await account.get_page()  # 预加载页面
    
    return {"message": "账号添加成功", "account_id": request.account_id}


@router.put("/accounts/{account_id}")
async def update_account(
    account_id: str,
    request: UpdateAccountRequest,
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """更新账号配置（启用/停用、优先级）"""
    account = account_manager.get_account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail=f"账号 {account_id} 不存在")
    
    # 更新配置
    if request.enabled is not None:
        account.config.enabled = request.enabled
        if request.enabled:
            # 启用账号，初始化浏览器
            await account.initialize()
            await account.get_page()
            # 立即检查登录状态和点数，确保状态更新
            await account.check_login_status()
            await account.check_credits()
            logger.info(f"账号 {account_id} 已启用，状态已更新")
        else:
            # 停用账号，关闭浏览器
            await account.close()
            # 更新状态为不可用
            status = account.get_status()
            status.is_available = False
            status.credits = None
            logger.info(f"账号 {account_id} 已停用")
    
    if request.priority is not None:
        account.config.priority = request.priority
    
    # 保存配置到文件
    config_path = ACCOUNTS_CONFIG_PATH if ACCOUNTS_CONFIG_PATH.exists() else None
    await account_manager.save_config(config_path)
    
    return {"message": "账号更新成功", "account_id": account_id}


@router.delete("/accounts/{account_id}")
async def delete_account(
    account_id: str,
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """删除账号"""
    account = account_manager.get_account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail=f"账号 {account_id} 不存在")
    
    # 关闭账号浏览器
    await account.close()
    
    # 从管理器移除
    account_manager.remove_account(account_id)
    
    # 保存配置
    config_path = ACCOUNTS_CONFIG_PATH if ACCOUNTS_CONFIG_PATH.exists() else None
    await account_manager.save_config(config_path)
    
    return {"message": "账号删除成功", "account_id": account_id}

