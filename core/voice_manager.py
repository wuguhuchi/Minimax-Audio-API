"""音色管理核心逻辑 - 上传和管理音色"""

import asyncio
import logging
from pathlib import Path
from typing import Optional

from utils.cloudflare import check_and_wait_cloudflare

logger = logging.getLogger(__name__)

# 音色克隆页面 URL
VOICE_CLONING_URL = "https://www.minimax.io/audio/voices-cloning"


async def upload_voice_from_page(
    page,
    audio_file_path: str,
    language: str,
    voice_name: str,
    gender: str,
    test_text: Optional[str] = None,
    description: Optional[str] = None,
    timeout: int = 120
) -> dict:
    """
    从 Playwright 页面上传音色
    
    Args:
        page: Playwright 页面对象
        audio_file_path: 音频文件路径（本地文件）
        language: 语言（如 "Chinese (Mandarin)", "English"）
        voice_name: 音色名称
        gender: 性别（"Male" 或 "Female"）
        test_text: 测试文本（可选，用于生成预览）
        description: 描述（可选）
        timeout: 超时时间（秒）
    
    Returns:
        包含音色信息的字典，如果失败返回 None
    """
    try:
        logger.info("开始上传音色")
        logger.debug(f"音频文件: {audio_file_path}, 语言: {language}, 音色名称: {voice_name}")
        
        # 等待页面加载完成
        await page.wait_for_load_state("networkidle")
        # 等待 Cloudflare 验证完成（如果触发）
        await check_and_wait_cloudflare(page, timeout=60)
        await asyncio.sleep(2)  # 额外等待确保页面完全加载
        
        # ==================== 步骤 1: 上传音频文件 ====================
        logger.info("步骤 1: 上传音频文件...")
        
        # 查找文件上传输入框
        file_input = await page.query_selector('input[type="file"]')
        if not file_input:
            raise Exception("未找到文件上传输入框")
        
        # 检查文件是否存在
        audio_path = Path(audio_file_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"音频文件不存在: {audio_file_path}")
        
        # 上传文件
        await file_input.set_input_files(str(audio_path.absolute()))
        logger.info(f"文件已上传: {audio_path.name}")
        
        # 等待文件上传完成
        await asyncio.sleep(3)
        
        # ==================== 步骤 2: 勾选同意条款 ====================
        logger.info("步骤 2: 勾选同意条款...")
        
        # 查找复选框
        checkbox = await page.query_selector('input[type="checkbox"].ant-checkbox-input')
        if checkbox:
            # 检查是否已勾选
            is_checked = await checkbox.is_checked()
            if not is_checked:
                await checkbox.click()
                logger.info("已勾选同意条款")
                await asyncio.sleep(0.5)
        else:
            logger.warning("未找到同意条款复选框，可能不需要勾选")
        
        # ==================== 步骤 3: 选择语言 ====================
        logger.info(f"步骤 3: 选择语言: {language}...")
        
        # 根据日志，语言选择流程：
        # 1. 点击语言选择器的显示项（span.ant-select-selection-item）
        # 2. 在下拉菜单中选择目标语言（div，包含 "cursor-pointer" 类名）
        
        try:
            # 先点击语言选择器的显示项（打开下拉菜单）
            language_display = await page.query_selector('span.ant-select-selection-item')
            if language_display:
                await language_display.click()
                await asyncio.sleep(1)
                logger.debug("已点击语言选择器，打开下拉菜单")
            else:
                # 尝试其他选择器
                language_input = await page.query_selector('input#rc_select_0')
                if language_input:
                    await language_input.click()
                    await asyncio.sleep(1)
                    logger.debug("已点击语言输入框")
            
            # 等待下拉菜单出现
            await asyncio.sleep(1)
            
            # 在下拉菜单中选择指定的语言
            # 语言选项是一个 DIV，包含语言名称文本，类名包含 "cursor-pointer" 和 "hover:bg-bg_gray_20"
            language_options = await page.query_selector_all('div[class*="cursor-pointer"]')
            language_selected = False
            
            for option in language_options:
                text = await option.text_content()
                if text and language in text:
                    await option.click()
                    logger.info(f"已选择语言: {text.strip()}")
                    await asyncio.sleep(0.5)
                    language_selected = True
                    break
            
            if not language_selected:
                # 如果没找到，尝试使用文本匹配（更宽泛的匹配）
                try:
                    language_locator = page.locator(f'div:has-text("{language}")').first
                    await language_locator.wait_for(state="visible", timeout=3000)
                    await language_locator.click()
                    logger.info(f"已选择语言: {language}（通过文本匹配）")
                    await asyncio.sleep(0.5)
                    language_selected = True
                except Exception as e:
                    logger.warning(f"选择语言时出错: {e}，继续执行")
                    
            if not language_selected:
                logger.warning(f"未找到语言选项: {language}，继续执行（可能已默认选择）")
                
        except Exception as e:
            logger.warning(f"选择语言过程中出错: {e}，继续执行")
        
        # ==================== 步骤 4: 填写测试文本并生成预览（可选） ====================
        logger.info("步骤 4: 生成预览...")
        
        # 如果提供了测试文本，先填写测试文本
        if test_text:
            logger.info("填写测试文本...")
            # 查找测试文本输入框（TEXTAREA）
            test_textarea = await page.query_selector('textarea.ant-input')
            if test_textarea:
                await test_textarea.click()
                await test_textarea.fill("")
                await test_textarea.fill(test_text)
                await asyncio.sleep(0.5)
                logger.info("测试文本已填写")
            else:
                logger.warning("未找到测试文本输入框，继续执行")
        else:
            logger.info("未提供测试文本，直接点击 Generate 按钮")
        
        # 点击 Generate 按钮（无论是否有测试文本都需要点击）
        # 根据用户提供的 HTML，Generate 按钮结构是：
        # <button>...<div><svg>...</svg><span class="ml-2">Generate</span></div></button>
        generate_button = None
        try:
            # 方法1: 查找包含 "Generate" 文本的 button 元素
            # 使用 XPath 或更精确的选择器
            generate_button = page.locator('button:has-text("Generate")').first
            await generate_button.wait_for(state="visible", timeout=5000)
            
            # 确保按钮可点击（不是 disabled 状态）
            is_disabled = await generate_button.get_attribute('disabled')
            if is_disabled:
                logger.warning("Generate 按钮处于禁用状态，等待启用...")
                # 等待按钮启用
                for _ in range(10):
                    await asyncio.sleep(1)
                    is_disabled = await generate_button.get_attribute('disabled')
                    if not is_disabled:
                        break
            
            await generate_button.click()
            logger.info("已点击 Generate 按钮")
            
            # 等待生成完成（需要更长时间，因为音频生成可能需要 10-30 秒）
            logger.info("等待音频生成完成...")
            await asyncio.sleep(10)  # 初始等待
            
            # 等待 Confirm 按钮出现（最多等待 30 秒）
            confirm_button = None
            max_wait_time = 30  # 最大等待时间（秒）
            wait_interval = 2   # 每次检查间隔（秒）
            waited_time = 0
            
            while waited_time < max_wait_time:
                try:
                    # 精确查找 Confirm 按钮：button 元素，包含 span 文本 "Confirm"
                    # 使用更精确的选择器，避免匹配到 label 中的文本
                    confirm_button = page.locator('button.ant-btn:has(span:has-text("Confirm"))').first
                    
                    # 检查按钮是否可见且可点击
                    is_visible = await confirm_button.is_visible()
                    if is_visible:
                        logger.info(f"找到 Confirm 按钮（等待了 {waited_time} 秒）")
                        break
                except Exception:
                    pass
                
                await asyncio.sleep(wait_interval)
                waited_time += wait_interval
                if waited_time % 5 == 0:  # 每 5 秒打印一次进度
                    logger.debug(f"等待 Confirm 按钮出现... ({waited_time}/{max_wait_time} 秒)")
            
            # 点击 Confirm 按钮
            if confirm_button:
                try:
                    await confirm_button.wait_for(state="visible", timeout=5000)
                    await confirm_button.click()
                    logger.info("已点击 Confirm 按钮")
                    await asyncio.sleep(2)
                except Exception as e:
                    logger.warning(f"点击 Confirm 按钮时出错: {e}")
            else:
                logger.warning("未找到 Confirm 按钮，可能生成未完成或已自动确认")
                
        except Exception as e:
            logger.warning(f"未找到或点击 Generate 按钮: {e}")
        
        # ==================== 步骤 5: 填写音色信息表单 ====================
        logger.info("步骤 5: 填写音色信息表单...")
        
        # 等待表单出现（voiceDesign 表单）
        try:
            await page.wait_for_selector('form.voiceDesign', timeout=10000)
            logger.info("音色信息表单已出现")
        except Exception:
            logger.warning("未找到音色信息表单，可能表单已存在或使用不同的选择器")
        
        # 填写音色名称
        name_input = await page.query_selector('input#name')
        if name_input:
            await name_input.click()
            await name_input.fill("")
            await name_input.fill(voice_name)
            await asyncio.sleep(0.3)
            logger.info(f"音色名称已填写: {voice_name}")
        else:
            raise Exception("未找到音色名称输入框 (input#name)")
        
        # 选择性别
        gender_input = await page.query_selector('input#gender')
        if gender_input:
            await gender_input.click()
            await asyncio.sleep(1)
            
            # 查找性别选项
            gender_options = await page.query_selector_all('div[class*="cursor-pointer"]')
            for option in gender_options:
                text = await option.text_content()
                if text and gender in text:
                    await option.click()
                    logger.info(f"已选择性别: {text.strip()}")
                    await asyncio.sleep(0.5)
                    break
            else:
                # 尝试使用文本匹配
                try:
                    gender_locator = page.locator(f'div:has-text("{gender}")').first
                    await gender_locator.click()
                    logger.info(f"已选择性别: {gender}")
                    await asyncio.sleep(0.5)
                except Exception as e:
                    logger.warning(f"选择性别时出错: {e}")
        else:
            logger.warning("未找到性别选择输入框 (input#gender)")
        
        # 填写描述（可选）
        if description:
            description_textarea = await page.query_selector('textarea#description')
            if description_textarea:
                await description_textarea.click()
                await description_textarea.fill("")
                await description_textarea.fill(description)
                await asyncio.sleep(0.3)
                logger.info(f"描述已填写: {description}")
        
        # ==================== 步骤 6: 保存音色 ====================
        logger.info("步骤 6: 保存音色...")
        
        # 点击 Save Voice 按钮
        save_button = None
        try:
            save_button = page.locator('span:has-text("Save Voice")').first
            await save_button.wait_for(state="visible", timeout=5000)
            await save_button.click()
            logger.info("已点击 Save Voice 按钮")
            
            # 等待保存完成（可能需要一些时间）
            await asyncio.sleep(3)
            
            # 检查是否跳转到音色库页面
            current_url = page.url
            if "voices" in current_url:
                logger.info(f"音色保存成功，已跳转到: {current_url}")
            else:
                logger.info("音色保存请求已提交，等待处理...")
            
        except Exception as e:
            logger.error(f"点击 Save Voice 按钮时出错: {e}")
            raise
        
        # 返回音色信息
        return {
            "voice_name": voice_name,
            "language": language,
            "gender": gender,
            "description": description,
            "status": "success",
            "message": "音色上传成功"
        }
        
    except Exception as e:
        logger.error(f"上传音色时出错: {e}", exc_info=True)
        return {
            "status": "error",
            "message": str(e)
        }

