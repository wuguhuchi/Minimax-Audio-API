"""健康检查路由"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health():
    """健康检查接口"""
    return {"status": "ok", "service": "Minimax Audio API", "version": "2.0.0"}


@router.get("/")
async def root():
    """根路径"""
    return {
        "service": "Minimax Audio API",
        "version": "2.0.0",
        "features": [
            "多账号支持",
            "智能调度（基于点数余量）",
            "账号状态监控"
        ],
        "endpoints": {
            "speech": "/v1/audio/speech",
            "accounts": "/accounts",
            "check_account": "/accounts/{account_id}/check-credits",
            "check_all": "/accounts/check-all-credits",
            "health": "/health"
        }
    }

