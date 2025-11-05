"""路由注册"""

from fastapi import APIRouter

from . import accounts, health, models, speech, voices

# 创建主路由器
api_router = APIRouter()

# 注册所有路由
api_router.include_router(speech.router)
api_router.include_router(accounts.router)
api_router.include_router(voices.router)
api_router.include_router(models.router)
api_router.include_router(health.router)

__all__ = ["api_router"]
