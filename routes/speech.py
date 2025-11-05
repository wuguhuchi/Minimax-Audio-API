"""语音生成路由"""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from core.audio_generator import generate_audio_from_page
from core.models import SpeechRequest
from providers.account_provider import get_account_manager
from utils.auth import verify_api_key_dependency

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/v1/audio/speech")
async def create_speech(
    request: SpeechRequest,
    account_manager=Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """
    OpenAI 兼容的文本转语音接口
    
    参考: https://platform.openai.com/docs/api-reference/audio/createSpeech
    
    支持多账号智能调度：
    - 如果不指定 account_id，系统会自动选择点数最多的账号
    - 如果指定 account_id，系统会使用指定的账号
    """
    if not request.input:
        raise HTTPException(status_code=400, detail="input 参数不能为空")
    
    if len(request.input) > 5000:
        raise HTTPException(status_code=400, detail="文本长度不能超过 5000 个字符")
    
    try:
        # 选择账号
        selected_account = None
        
        if request.account_id:
            # 使用指定的账号
            selected_account = account_manager.get_account(request.account_id)
            if not selected_account:
                raise HTTPException(
                    status_code=404,
                    detail=f"账号 {request.account_id} 不存在"
                )
            # 检查账号是否启用
            if not selected_account.config.enabled:
                raise HTTPException(
                    status_code=400,
                    detail=f"账号 {request.account_id} 已停用，无法使用"
                )
            logger.info(f"使用指定账号: {request.account_id}")
        else:
            # 自动选择最佳账号
            selected_account = account_manager.select_best_account()
            if not selected_account:
                raise HTTPException(
                    status_code=503,
                    detail="没有可用的账号（所有账号点数不足或未登录）"
                )
        
        # 获取账号的页面
        page = await selected_account.get_page()
        
        # 生成音频（如果指定了模型或音色名称，会先选择模型或音色）
        # model 参数用于指定模型名称（兼容 OpenAI API，但实际使用 Minimax 的模型名称）
        # voice 参数用于指定音色名称（兼容 OpenAI API，但实际使用 Minimax 的自定义音色名称）
        audio_data = await generate_audio_from_page(
            page, 
            request.input, 
            voice_name=request.voice if request.voice != "alloy" else None,
            model_name=request.model if request.model != "tts-1" else None
        )
        
        if audio_data is None:
            raise HTTPException(status_code=500, detail="音频生成失败")
        
        # 生成后更新点数（异步，不阻塞响应）
        asyncio.create_task(selected_account.check_credits())
        
        # 根据 response_format 返回相应格式
        if request.response_format == "mp3":
            media_type = "audio/mpeg"
        elif request.response_format == "opus":
            media_type = "audio/opus"
        elif request.response_format == "aac":
            media_type = "audio/aac"
        elif request.response_format == "flac":
            media_type = "audio/flac"
        else:
            media_type = "audio/mpeg"
        
        # 返回音频流
        return StreamingResponse(
            iter([audio_data]),
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="speech.{request.response_format}"',
                "X-Account-Id": selected_account.config.account_id,  # 返回使用的账号ID
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"生成音频时出错: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"生成音频时出错: {str(e)}")

