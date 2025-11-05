"""音色管理路由"""

import asyncio
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form

from core.account_manager import AccountManager
from core.models import AddVoiceRequest, SyncVoiceRequest
from core.voice_manager import VOICE_CLONING_URL, upload_voice_from_page
from providers.account_provider import get_account_manager
from utils.auth import verify_api_key_dependency
from utils.file_utils import AUDIO_OUTPUT_DIR
from utils.voice_config import add_voice_to_config, get_all_voices_from_config, get_voice_from_config
from utils.cloudflare import check_and_wait_cloudflare

logger = logging.getLogger(__name__)

router = APIRouter()

# 音色上传临时目录
VOICE_UPLOAD_DIR = Path("voice_uploads")
VOICE_UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/voices/add")
async def add_voice(
    audio_file: UploadFile = File(..., description="音频文件"),
    language: str = Form(..., description="语言"),
    voice_name: str = Form(..., description="音色名称"),
    gender: str = Form(..., description="性别"),
    test_text: Optional[str] = Form(None, description="测试文本（可选）"),
    description: Optional[str] = Form(None, description="描述（可选）"),
    account_id: Optional[str] = Form(None, description="账号ID（可选）"),
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """
    添加新音色
    
    流程：
    1. 上传音频文件
    2. 勾选同意条款
    3. 选择语言
    4. （可选）填写测试文本并生成预览
    5. 填写音色信息（名称、性别、描述）
    6. 保存音色
    """
    # 验证文件大小（最大 20MB）
    max_size = 20 * 1024 * 1024  # 20MB
    file_content = await audio_file.read()
    file_size = len(file_content)
    
    if file_size > max_size:
        raise HTTPException(
            status_code=400,
            detail=f"音频文件大小超过限制（最大 20MB）: {file_size / 1024 / 1024:.2f}MB"
        )
    
    # 验证文件格式
    valid_extensions = ['.wav', '.mp3', '.mpeg', '.mp4', '.m4a', '.avi', '.mov', '.wmv', '.flv', '.mkv', '.webm']
    file_extension = Path(audio_file.filename).suffix.lower()
    if file_extension not in valid_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的音频文件格式: {file_extension}，支持的格式: {', '.join(valid_extensions)}"
        )
    
    # 保存上传的文件到临时目录
    import uuid
    import datetime
    
    # 生成唯一文件名
    file_id = uuid.uuid4().hex[:8]
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    safe_filename = f"{timestamp}_{file_id}{file_extension}"
    audio_path = VOICE_UPLOAD_DIR / safe_filename
    
    try:
        # 保存文件
        with open(audio_path, 'wb') as f:
            f.write(file_content)
        logger.info(f"音频文件已保存到: {audio_path}")
        
        # 选择账号
        selected_account = None
        
        if account_id:
            # 使用指定的账号
            selected_account = account_manager.get_account(account_id)
            if not selected_account:
                raise HTTPException(
                    status_code=404,
                    detail=f"账号 {account_id} 不存在"
                )
            if not selected_account.config.enabled:
                raise HTTPException(
                    status_code=400,
                    detail=f"账号 {account_id} 已停用，无法使用"
                )
            logger.info(f"使用指定账号: {account_id}")
        else:
            # 自动选择最佳账号
            selected_account = account_manager.select_best_account()
            if not selected_account:
                raise HTTPException(
                    status_code=503,
                    detail="没有可用的账号（所有账号点数不足或未登录）"
                )
        
        # 获取账号的页面（如果不在音色克隆页面，需要导航）
        page = await selected_account.get_page()
        current_url = page.url
        
        # 如果不在音色克隆页面，导航到该页面
        if "voices-cloning" not in current_url:
            logger.info("导航到音色克隆页面...")
            await page.goto(VOICE_CLONING_URL, wait_until="networkidle", timeout=60000)
            await page.wait_for_load_state("networkidle")
            # 等待 Cloudflare 验证完成（如果触发）
            await check_and_wait_cloudflare(page, timeout=60)
            await asyncio.sleep(2)
        
        # 上传音色
        result = await upload_voice_from_page(
            page=page,
            audio_file_path=str(audio_path.absolute()),
            language=language,
            voice_name=voice_name,
            gender=gender,
            test_text=test_text,
            description=description
        )
        
        if result.get("status") == "error":
            raise HTTPException(
                status_code=500,
                detail=f"上传音色失败: {result.get('message')}"
            )
        
        # 保存音色到配置文件
        try:
            add_voice_to_config(
                voice_name=voice_name,
                language=language,
                gender=gender,
                description=description,
                audio_file_path=str(audio_path.absolute()),
                account_id=selected_account.config.account_id
            )
            logger.info(f"音色 {voice_name} 已保存到配置文件")
        except Exception as e:
            logger.warning(f"保存音色到配置文件时出错: {e}", exc_info=True)
        
        # 同步音色到其他启用的账号
        sync_results = []
        enabled_accounts = []
        try:
            # 获取所有启用的账号（除了当前账号）
            enabled_accounts = [
                acc for acc in account_manager.accounts.values()
                if acc.config.enabled and acc.config.account_id != selected_account.config.account_id
            ]
            
            if enabled_accounts:
                logger.info(f"开始同步音色 {voice_name} 到 {len(enabled_accounts)} 个其他账号...")
                
                # 并发同步到其他账号
                sync_tasks = []
                for account in enabled_accounts:
                    sync_tasks.append(_sync_voice_to_account(
                        account=account,
                        audio_file_path=str(audio_path.absolute()),
                        language=language,
                        voice_name=voice_name,
                        gender=gender,
                        test_text=test_text,
                        description=description
                    ))
                
                sync_results = await asyncio.gather(*sync_tasks, return_exceptions=True)
                
                # 统计同步结果
                success_count = sum(1 for r in sync_results if isinstance(r, dict) and r.get("success"))
                failed_count = len(sync_results) - success_count
                logger.info(f"音色同步完成: 成功 {success_count} 个，失败 {failed_count} 个")
                
                # 更新配置文件中的账号列表
                for i, result in enumerate(sync_results):
                    if isinstance(result, dict) and result.get("success"):
                        account_id = enabled_accounts[i].config.account_id
                        try:
                            add_voice_to_config(
                                voice_name=voice_name,
                                language=language,
                                gender=gender,
                                description=description,
                                account_id=account_id
                            )
                        except Exception as e:
                            logger.warning(f"更新账号 {account_id} 的配置时出错: {e}")
            else:
                logger.info("没有其他启用的账号需要同步")
        except Exception as e:
            logger.error(f"同步音色到其他账号时出错: {e}", exc_info=True)
            # 同步失败不影响主流程，只记录警告
        
        # 构建同步结果列表
        sync_results_list = []
        if sync_results and enabled_accounts:
            for i, r in enumerate(sync_results):
                if i < len(enabled_accounts):
                    sync_results_list.append({
                        "account_id": enabled_accounts[i].config.account_id,
                        "success": isinstance(r, dict) and r.get("success", False),
                        "message": r.get("message") if isinstance(r, dict) else str(r) if isinstance(r, Exception) else "未知错误"
                    })
        
        return {
            "message": "音色添加成功",
            "voice": result,
            "account_id": selected_account.config.account_id,
            "sync_results": sync_results_list
        }
        
    except HTTPException:
        # 清理临时文件
        if audio_path.exists():
            try:
                audio_path.unlink()
            except Exception:
                pass
        raise
    except Exception as e:
        # 清理临时文件
        if audio_path.exists():
            try:
                audio_path.unlink()
            except Exception:
                pass
        logger.error(f"添加音色时出错: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"添加音色时出错: {str(e)}")


async def _sync_voice_to_account(
    account,
    audio_file_path: str,
    language: str,
    voice_name: str,
    gender: str,
    test_text: Optional[str] = None,
    description: Optional[str] = None
) -> dict:
    """
    同步音色到指定账号
    
    Args:
        account: 账号对象
        audio_file_path: 音频文件路径
        language: 语言
        voice_name: 音色名称
        gender: 性别
        test_text: 测试文本
        description: 描述
    
    Returns:
        包含同步结果的字典
    """
    try:
        page = await account.get_page()
        current_url = page.url
        
        # 如果不在音色克隆页面，导航到该页面
        if "voices-cloning" not in current_url:
            logger.info(f"账号 {account.config.account_id} 导航到音色克隆页面...")
            await page.goto(VOICE_CLONING_URL, wait_until="networkidle", timeout=60000)
            await page.wait_for_load_state("networkidle")
            # 等待 Cloudflare 验证完成（如果触发）
            await check_and_wait_cloudflare(page, timeout=60)
            await asyncio.sleep(2)
        
        # 上传音色
        result = await upload_voice_from_page(
            page=page,
            audio_file_path=audio_file_path,
            language=language,
            voice_name=voice_name,
            gender=gender,
            test_text=test_text,
            description=description
        )
        
        if result.get("status") == "error":
            return {
                "success": False,
                "message": f"上传失败: {result.get('message')}"
            }
        
        logger.info(f"账号 {account.config.account_id} 同步音色 {voice_name} 成功")
        return {
            "success": True,
            "message": "同步成功"
        }
    except Exception as e:
        logger.error(f"账号 {account.config.account_id} 同步音色 {voice_name} 时出错: {e}", exc_info=True)
        return {
            "success": False,
            "message": str(e)
        }


@router.get("/voices")
async def get_voices(
    account_id: Optional[str] = None,
    account_manager: AccountManager = Depends(get_account_manager),
    use_cache: bool = True,
    _: bool = verify_api_key_dependency
):
    """
    获取音色列表
    
    优先从本地配置文件读取，如果配置为空或不存在，则从页面获取
    
    Args:
        account_id: 账号ID（可选，用于从页面获取时使用）
        use_cache: 是否使用缓存（配置文件），默认为 True
    """
    try:
        # 优先从配置文件读取
        if use_cache:
            try:
                voices_config = get_all_voices_from_config()
                if voices_config:
                    logger.info(f"从配置文件读取到 {len(voices_config)} 个音色")
                    # 转换为 API 返回格式
                    voices = []
                    for voice_config in voices_config:
                        voices.append({
                            "name": voice_config.voice_name,
                            "icon_url": "",  # 配置文件中不存储图标URL
                            "tags": [],
                            "extra_tags": [],
                            "description": voice_config.description or "",
                            "is_selected": False,
                            "language": voice_config.language,
                            "gender": voice_config.gender,
                            "account_ids": voice_config.account_ids or []
                        })
                    
                    return {
                        "message": "获取音色列表成功（来自配置文件）",
                        "voices": voices,
                        "account_id": None,
                        "count": len(voices),
                        "source": "config"
                    }
            except Exception as e:
                logger.warning(f"从配置文件读取音色时出错: {e}，将从页面获取")
        
        # 如果配置文件为空或读取失败，从页面获取
        logger.info("从页面获取音色列表...")
        # 选择账号
        selected_account = None
        
        if account_id:
            # 使用指定的账号
            selected_account = account_manager.get_account(account_id)
            if not selected_account:
                raise HTTPException(
                    status_code=404,
                    detail=f"账号 {account_id} 不存在"
                )
            if not selected_account.config.enabled:
                raise HTTPException(
                    status_code=400,
                    detail=f"账号 {account_id} 已停用，无法使用"
                )
            logger.info(f"使用指定账号获取音色列表: {account_id}")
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
        current_url = page.url
        
        # 如果不在音色库页面，导航到该页面
        VOICES_URL = "https://www.minimax.io/audio/voices"
        if "voices" not in current_url:
            logger.info("导航到音色库页面...")
            await page.goto(VOICES_URL, wait_until="networkidle", timeout=60000)
            await page.wait_for_load_state("networkidle")
            # 等待 Cloudflare 验证完成（如果触发）
            await check_and_wait_cloudflare(page, timeout=60)
            await asyncio.sleep(2)
        
        # 确保在 My Voices Tab
        try:
            # 等待页面稳定
            await page.wait_for_load_state("domcontentloaded")
            await asyncio.sleep(1)
            
            # 等待 My Voices Tab 出现（可能在 modal 中，也可能在页面上）
            logger.info("查找 My Voices Tab...")
            try:
                # 先尝试等待 Tab 出现
                await page.wait_for_selector('div[data-node-key="MyVoices"]', timeout=5000)
            except Exception:
                logger.warning("My Voices Tab 未找到，可能页面结构已变化")
            
            # 使用 JavaScript 直接点击，避免 Playwright 的点击超时问题
            result = await page.evaluate("""
                () => {
                    // 查找 My Voices Tab（可能在 modal 中，也可能在页面上）
                    let myVoicesTab = document.querySelector('div.ant-modal div[data-node-key="MyVoices"]');
                    if (!myVoicesTab) {
                        myVoicesTab = document.querySelector('div[data-node-key="MyVoices"]');
                    }
                    
                    if (!myVoicesTab) {
                        return { success: false, message: '未找到 My Voices Tab' };
                    }
                    
                    // 检查是否已选中
                    const isActive = myVoicesTab.classList.contains('ant-tabs-tab-active');
                    if (isActive) {
                        return { success: true, message: 'My Voices Tab 已选中' };
                    }
                    
                    // 确保元素可见和可点击
                    if (myVoicesTab.offsetParent === null) {
                        return { success: false, message: 'My Voices Tab 不可见' };
                    }
                    
                    // 点击 Tab
                    myVoicesTab.click();
                    return { success: true, message: '已点击 My Voices Tab' };
                }
            """)
            
            if result.get('success'):
                logger.info(result.get('message', '已切换到 My Voices Tab'))
                await asyncio.sleep(2)  # 等待 Tab 切换和内容加载
            else:
                logger.warning(result.get('message', '切换 My Voices Tab 失败'))
            
            # 等待音色列表加载
            logger.info("等待音色列表加载...")
            try:
                await page.wait_for_selector('#voice-selection-scroll-list', timeout=10000)
                await asyncio.sleep(1)  # 额外等待确保内容加载完成
            except Exception as e:
                logger.warning(f"等待音色列表加载超时: {e}，继续尝试提取音色列表")
        except Exception as e:
            logger.warning(f"切换到 My Voices Tab 时出错: {e}，继续尝试提取音色列表")
        
        # 解析音色列表
        voices = await page.evaluate("""
            () => {
                const voiceList = document.querySelector('#voice-selection-scroll-list');
                if (!voiceList) {
                    return [];
                }
                
                const voiceItems = voiceList.querySelectorAll('div.group');
                const voices = [];
                
                voiceItems.forEach((item) => {
                    try {
                        // 提取音色名称
                        const nameElement = item.querySelector('h4');
                        const name = nameElement ? nameElement.textContent.trim() : '';
                        
                        // 提取音色图标
                        const imgElement = item.querySelector('img[alt="voice icon"]');
                        const iconUrl = imgElement ? imgElement.src : '';
                        
                        // 提取标签（如 "Instant Clone"）
                        const tags = [];
                        const tagElements = item.querySelectorAll('span.text-brand_00');
                        tagElements.forEach(tag => {
                            const tagText = tag.textContent.trim();
                            if (tagText) {
                                tags.push(tagText);
                            }
                        });
                        
                        // 提取额外标签（如 "+2"）
                        const extraTags = [];
                        const extraTagElements = item.querySelectorAll('span.bg-bg_gray_15');
                        extraTagElements.forEach(tag => {
                            const tagText = tag.textContent.trim();
                            if (tagText) {
                                extraTags.push(tagText);
                            }
                        });
                        
                        // 提取描述（如果有）
                        const descElement = item.querySelector('p.text-text_02');
                        const description = descElement ? descElement.textContent.trim() : '';
                        
                        // 检查是否已选中
                        const selectedButton = item.querySelector('div.bg-brand_00');
                        const isSelected = selectedButton && selectedButton.textContent.includes('Selected');
                        
                        if (name) {
                            voices.push({
                                name: name,
                                icon_url: iconUrl,
                                tags: tags,
                                extra_tags: extraTags,
                                description: description,
                                is_selected: isSelected || false
                            });
                        }
                    } catch (e) {
                        console.error('解析音色项时出错:', e);
                    }
                });
                
                return voices;
            }
        """)
        
        logger.info(f"成功获取 {len(voices)} 个音色")
        
        return {
            "message": "获取音色列表成功（来自页面）",
            "voices": voices,
            "account_id": selected_account.config.account_id,
            "count": len(voices),
            "source": "page"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取音色列表时出错: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取音色列表时出错: {str(e)}")


@router.post("/voices/sync")
async def sync_voice(
    request: SyncVoiceRequest,
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """
    手动同步音色到其他账号
    
    Args:
        request: 同步请求，包含 voice_name 和可选的 account_id
    """
    try:
        voice_name = request.voice_name
        account_id = request.account_id
        
        # 从配置文件获取音色信息
        voice_config = get_voice_from_config(voice_name)
        if not voice_config:
            raise HTTPException(
                status_code=404,
                detail=f"音色 {voice_name} 不存在于配置文件中"
            )
        
        # 检查是否有音频文件路径
        if not voice_config.audio_file_path or not Path(voice_config.audio_file_path).exists():
            raise HTTPException(
                status_code=400,
                detail=f"音色 {voice_name} 的音频文件不存在，无法同步"
            )
        
        # 确定要同步到的账号列表
        if account_id:
            # 同步到指定账号
            target_account = account_manager.get_account(account_id)
            if not target_account:
                raise HTTPException(
                    status_code=404,
                    detail=f"账号 {account_id} 不存在"
                )
            if not target_account.config.enabled:
                raise HTTPException(
                    status_code=400,
                    detail=f"账号 {account_id} 已停用，无法同步"
                )
            # 检查是否已经同步过
            if account_id in voice_config.account_ids:
                return {
                    "message": f"音色 {voice_name} 已存在于账号 {account_id}",
                    "voice_name": voice_name,
                    "sync_results": [{
                        "account_id": account_id,
                        "success": True,
                        "message": "音色已存在"
                    }]
                }
            target_accounts = [target_account]
        else:
            # 同步到所有启用的账号（排除已经同步过的账号）
            enabled_accounts = [
                acc for acc in account_manager.accounts.values()
                if acc.config.enabled and acc.config.account_id not in voice_config.account_ids
            ]
            if not enabled_accounts:
                return {
                    "message": f"音色 {voice_name} 已同步到所有启用的账号",
                    "voice_name": voice_name,
                    "sync_results": []
                }
            target_accounts = enabled_accounts
        
        logger.info(f"开始同步音色 {voice_name} 到 {len(target_accounts)} 个账号...")
        
        # 并发同步到其他账号
        sync_tasks = []
        for account in target_accounts:
            sync_tasks.append(_sync_voice_to_account(
                account=account,
                audio_file_path=voice_config.audio_file_path,
                language=voice_config.language,
                voice_name=voice_name,
                gender=voice_config.gender,
                test_text=None,  # 同步时不需要测试文本
                description=voice_config.description
            ))
        
        sync_results = await asyncio.gather(*sync_tasks, return_exceptions=True)
        
        # 统计同步结果
        success_count = sum(1 for r in sync_results if isinstance(r, dict) and r.get("success"))
        failed_count = len(sync_results) - success_count
        logger.info(f"音色同步完成: 成功 {success_count} 个，失败 {failed_count} 个")
        
        # 更新配置文件中的账号列表
        for i, result in enumerate(sync_results):
            if isinstance(result, dict) and result.get("success"):
                account_id_synced = target_accounts[i].config.account_id
                try:
                    add_voice_to_config(
                        voice_name=voice_name,
                        language=voice_config.language,
                        gender=voice_config.gender,
                        description=voice_config.description,
                        account_id=account_id_synced
                    )
                except Exception as e:
                    logger.warning(f"更新账号 {account_id_synced} 的配置时出错: {e}")
        
        # 构建同步结果列表
        sync_results_list = []
        for i, r in enumerate(sync_results):
            sync_results_list.append({
                "account_id": target_accounts[i].config.account_id,
                "success": isinstance(r, dict) and r.get("success", False),
                "message": r.get("message") if isinstance(r, dict) else str(r) if isinstance(r, Exception) else "未知错误"
            })
        
        return {
            "message": f"音色同步完成: 成功 {success_count} 个，失败 {failed_count} 个",
            "voice_name": voice_name,
            "sync_results": sync_results_list
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"同步音色时出错: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"同步音色时出错: {str(e)}")

