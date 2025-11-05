"""认证工具 - 基于 Header 的 API 认证"""

import logging
import os
from typing import Optional

# 加载 .env 文件（如果存在）
from dotenv import load_dotenv

load_dotenv()

from fastapi import Depends, Header, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger(__name__)

# 从环境变量读取 API Key
API_KEY = os.getenv("API_KEY", "")

# 如果未设置 API_KEY，则禁用认证（用于开发环境）
AUTH_ENABLED = os.getenv("AUTH_ENABLED", "true").lower() == "true"

# HTTP Bearer 认证方案
security = HTTPBearer(auto_error=False)


async def verify_api_key(
    authorization: Optional[HTTPAuthorizationCredentials] = Security(security),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key")
) -> bool:
    """
    验证 API Key
    
    支持两种方式：
    1. Bearer Token: Authorization: Bearer <token>
    2. X-API-Key Header: X-API-Key: <key>
    
    Args:
        authorization: Bearer token（来自 Authorization header）
        x_api_key: API Key（来自 X-API-Key header）
    
    Returns:
        True 如果认证成功，否则抛出 HTTPException
    """
    # 如果认证未启用，直接通过
    if not AUTH_ENABLED:
        logger.debug("认证已禁用，跳过验证")
        return True
    
    # 如果未配置 API_KEY，警告但不阻止（开发环境）
    if not API_KEY:
        logger.warning("API_KEY 未配置，但认证已启用。建议在 .env 文件中设置 API_KEY")
        return True
    
    # 尝试从两种方式获取 token
    token = None
    if authorization and authorization.credentials:
        token = authorization.credentials
    elif x_api_key:
        token = x_api_key
    
    # 如果未提供 token
    if not token:
        logger.warning("请求缺少认证信息")
        raise HTTPException(
            status_code=401,
            detail="缺少认证信息。请提供 Authorization: Bearer <token> 或 X-API-Key: <key>"
        )
    
    # 验证 token
    if token != API_KEY:
        logger.warning(f"无效的 API Key（前8位: {token[:8]}...）")
        raise HTTPException(
            status_code=403,
            detail="无效的 API Key"
        )
    
    logger.debug("API Key 验证成功")
    return True


# 创建依赖项，用于路由保护
# 注意：verify_api_key 本身已经是一个异步函数，可以直接作为依赖项使用
verify_api_key_dependency = Depends(verify_api_key)

