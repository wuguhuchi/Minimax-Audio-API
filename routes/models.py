"""模型管理路由"""

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from core.account_manager import AccountManager
from providers.account_provider import get_account_manager
from utils.auth import verify_api_key_dependency
from utils.cloudflare import check_and_wait_cloudflare

logger = logging.getLogger(__name__)

router = APIRouter()

# 音频生成页面 URL
MINIMAX_TTS_URL = "https://www.minimax.io/audio/text-to-speech"

# 获取模型列表的 JavaScript 代码
GET_MODELS_SCRIPT = """
    () => {
        try {
            // 查找模型选择器
            const modelSelect = document.querySelector('.tts-model-select .ant-select');
            if (!modelSelect) {
                return { error: '模型选择器未找到' };
            }
            
            // 点击模型选择器打开下拉菜单
            const selector = modelSelect.querySelector('.ant-select-selector');
            if (selector) {
                selector.click();
            }
            
            // 等待下拉菜单出现（这里只是触发点击，实际等待在 Python 中处理）
            return { success: true, message: '已点击模型选择器' };
        } catch (e) {
            return { error: e.message };
        }
    }
"""

# 提取模型列表的 JavaScript 代码
EXTRACT_MODELS_SCRIPT = """
    () => {
        try {
            // 查找下拉菜单容器（尝试多种选择器）
            let dropdown = document.querySelector('.ant-select-dropdown.model-select-dropdown');
            if (!dropdown) {
                // 尝试查找其他可能的下拉菜单选择器
                dropdown = document.querySelector('.ant-select-dropdown');
                if (!dropdown) {
                    // 尝试查找所有包含 model-select 的 dropdown
                    const allDropdowns = document.querySelectorAll('.ant-select-dropdown');
                    for (const d of allDropdowns) {
                        if (d.querySelector('.ant-select-item')) {
                            dropdown = d;
                            break;
                        }
                    }
                }
            }
            
            if (!dropdown) {
                return { error: '模型下拉菜单未找到，可能未打开' };
            }
            
            // 查找所有模型选项（直接使用 NodeList，不转换为数组）
            const items = dropdown.querySelectorAll('.ant-select-item');
            const models = [];
            const itemsLength = items.length;
            
            // 使用传统 for 循环，性能更好
            for (let index = 0; index < itemsLength; index++) {
                const item = items[index];
                try {
                    // 一次性查找所有需要的元素，减少 DOM 查询次数
                    const nameContainer = item.querySelector('div.flex.items-center');
                    
                    // 提取模型名称
                    let name = '';
                    if (nameContainer) {
                        const nameElement = nameContainer.querySelector('p.text-text_00.text-sm');
                        name = nameElement ? nameElement.textContent.trim() : '';
                    }
                    // 如果没找到，尝试直接查找
                    if (!name) {
                        const nameElement = item.querySelector('p.text-text_00.text-sm');
                        name = nameElement ? nameElement.textContent.trim() : '';
                    }
                    
                    // 如果还是没有名称，跳过这个项目
                    if (!name) {
                        continue;
                    }
                    
                    // 提取图片 URL（只查找一次）
                    const imgElement = item.querySelector('img');
                    const imageUrl = imgElement ? imgElement.src : '';
                    const imageAlt = imgElement ? imgElement.alt : '';
                    
                    // 提取描述（只查找一次）
                    const descElement = item.querySelector('p.text-text_01.text-xs');
                    const description = descElement ? descElement.textContent.trim() : '';
                    
                    // 提取标签（复用 nameContainer，避免重复查询）
                    const tags = [];
                    if (nameContainer) {
                        // 查找 "New" 标签
                        const newTag = nameContainer.querySelector('div.bg-text_00');
                        if (newTag && newTag.textContent.trim() === 'New') {
                            tags.push('New');
                        }
                        // 查找价格标签
                        const cheaperTag = nameContainer.querySelector('div.bg-bg_gray_30');
                        if (cheaperTag && cheaperTag.textContent.trim().includes('cheaper')) {
                            tags.push(cheaperTag.textContent.trim());
                        }
                    }
                    
                    // 检查是否已选中
                    const isSelected = item.classList.contains('ant-select-item-option-selected');
                    
                    // 获取模型 ID
                    const modelId = item.getAttribute('id') || '';
                    
                    models.push({
                        id: modelId,
                        name: name,
                        image_url: imageUrl,
                        image_alt: imageAlt,
                        description: description,
                        tags: tags,
                        is_selected: isSelected
                    });
                } catch (e) {
                    // 静默处理错误，继续处理下一个（移除 console.error 减少开销）
                }
            }
            
            return {
                success: true,
                models: models,
                count: models.length
            };
        } catch (e) {
            return { error: e.message };
        }
    }
"""


@router.get("/v1/models")
async def get_models(
    account_id: Optional[str] = None,
    account_manager: AccountManager = Depends(get_account_manager),
    _: bool = verify_api_key_dependency
):
    """
    获取可用的模型列表
    
    Args:
        account_id: 可选，指定使用的账号ID（如果不指定则自动选择）
    
    Returns:
        模型列表
    """
    try:
        # 选择账号
        if account_id:
            selected_account = account_manager.accounts.get(account_id)
            if not selected_account:
                raise HTTPException(status_code=404, detail=f"账号 {account_id} 不存在")
            if not selected_account.config.enabled:
                raise HTTPException(status_code=400, detail=f"账号 {account_id} 未启用")
        else:
            selected_account = account_manager.select_best_account()
            if not selected_account:
                raise HTTPException(status_code=503, detail="没有可用的账号")
        
        # 获取页面
        page = await selected_account.get_page()
        current_url = page.url
        
        # 如果不在音频生成页面，导航到该页面
        if "text-to-speech" not in current_url:
            logger.info("导航到音频生成页面...")
            await page.goto(MINIMAX_TTS_URL, wait_until="networkidle", timeout=60000)
            await page.wait_for_load_state("networkidle")
            # 等待 Cloudflare 验证完成（如果触发）
            await check_and_wait_cloudflare(page, timeout=60)
            await asyncio.sleep(2)
        
        # 等待页面加载完成（减少等待时间）
        await page.wait_for_load_state("domcontentloaded")
        # 等待模型选择器可见即可，不需要等待整个页面 networkidle
        try:
            await page.wait_for_selector('.tts-model-select', timeout=5000, state='visible')
        except Exception:
            await page.wait_for_load_state("networkidle")
            await asyncio.sleep(0.5)
        
        # 使用 Playwright 的方式点击模型选择器
        logger.info("点击模型选择器...")
        try:
            # 查找模型选择器
            model_select_selector = page.locator('.tts-model-select .ant-select-selector')
            await model_select_selector.wait_for(state='visible', timeout=10000)
            await model_select_selector.click()
            logger.info("已点击模型选择器")
        except Exception as e:
            logger.error(f"点击模型选择器失败: {e}")
            raise HTTPException(status_code=500, detail=f"无法点击模型选择器: {str(e)}")
        
        # 等待下拉菜单出现
        try:
            dropdown_selector = page.locator('.ant-select-dropdown.model-select-dropdown')
            await dropdown_selector.wait_for(state='visible', timeout=5000)
            await asyncio.sleep(0.5)  # 等待动画完成
            logger.info("下拉菜单已出现")
        except Exception as e:
            logger.warning(f"等待下拉菜单超时: {e}，尝试直接提取")
            # 尝试再次点击（可能第一次点击没有成功）
            try:
                await asyncio.sleep(0.5)
                model_select_selector = page.locator('.tts-model-select .ant-select-selector')
                await model_select_selector.click()
                await asyncio.sleep(0.5)
                dropdown_selector = page.locator('.ant-select-dropdown.model-select-dropdown')
                await dropdown_selector.wait_for(state='visible', timeout=3000)
                logger.info("重试后下拉菜单已出现")
            except Exception as retry_e:
                logger.warning(f"重试点击也失败: {retry_e}，继续尝试提取")
        
        # 提取模型列表
        logger.info("提取模型列表...")
        # 使用 asyncio.wait_for 设置超时，避免长时间等待
        try:
            result = await asyncio.wait_for(
                page.evaluate(EXTRACT_MODELS_SCRIPT),
                timeout=10.0
            )
        except asyncio.TimeoutError:
            raise HTTPException(status_code=500, detail="提取模型列表超时（超过10秒）")
        
        if result.get("error"):
            # 如果下拉菜单未找到，尝试再次点击并等待
            if "下拉菜单未找到" in result.get("error", "") or "未找到" in result.get("error", ""):
                logger.info("下拉菜单未找到，尝试再次点击...")
                try:
                    # 再次点击模型选择器
                    model_select_selector = page.locator('.tts-model-select .ant-select-selector')
                    await model_select_selector.click()
                    await asyncio.sleep(1)
                    # 再次尝试提取
                    result = await page.evaluate(EXTRACT_MODELS_SCRIPT)
                    if result.get("error"):
                        raise HTTPException(status_code=500, detail=f"提取模型列表失败: {result.get('error')}")
                except Exception as e:
                    logger.error(f"重试提取失败: {e}")
                    raise HTTPException(status_code=500, detail=f"无法打开或提取模型列表: {str(e)}")
            else:
                raise HTTPException(status_code=500, detail=f"提取模型列表失败: {result.get('error')}")
        
        # 检查是否成功提取到模型
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=f"提取模型列表失败: {result.get('error', '未知错误')}")
        
        models = result.get("models", [])
        logger.info(f"成功获取 {len(models)} 个模型")
        
        # 关闭下拉菜单（点击页面任意空白位置，让选择框收起来）
        try:
            logger.debug("点击页面空白位置关闭下拉菜单...")
            # 点击页面主体区域（不是下拉菜单区域），使用合适的坐标避免点击到其他元素
            await page.click('body', position={'x': 100, 'y': 100})
            await asyncio.sleep(0.2)  # 等待动画完成
            logger.debug("下拉菜单已关闭")
        except Exception as e:
            logger.warning(f"关闭下拉菜单时出错: {e}，但不影响结果")
        
        return {
            "message": "获取模型列表成功",
            "models": models,
            "count": len(models),
            "account_id": selected_account.config.account_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取模型列表时出错: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取模型列表时出错: {str(e)}")

