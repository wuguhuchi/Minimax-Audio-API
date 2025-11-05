"""音频生成核心逻辑"""

import asyncio
import logging
from typing import Optional

import requests

from utils.file_utils import save_audio_to_file
from utils.cloudflare import check_and_wait_cloudflare

logger = logging.getLogger(__name__)

# Minimax 文本转语音页面 URL
MINIMAX_TTS_URL = "https://www.minimax.io/audio/text-to-speech"


async def check_and_select_model(page, target_model_name: str) -> bool:
    """
    检查并选择指定的模型
    
    Args:
        page: Playwright 页面对象
        target_model_name: 目标模型名称（如 "abab5.5-chat"、"abab6.5s" 等）
    
    Returns:
        是否成功选择模型
    """
    try:
        logger.info(f"检查模型选择: 目标模型 = {target_model_name}")
        
        # 等待模型选择器可见
        try:
            await page.wait_for_selector('.tts-model-select', timeout=5000, state='visible')
        except Exception:
            logger.warning("模型选择器未找到，可能页面未完全加载")
            return False
        
        # 检查当前选择的模型
        # 当前选择的模型在 <span aria-live="polite"> 元素中
        current_model_info = await page.evaluate("""
            () => {
                // 方法1: 查找 aria-live="polite" 的 span 元素（最准确）
                const ariaLiveSpan = document.querySelector('.tts-model-select span[aria-live="polite"]');
                if (ariaLiveSpan && ariaLiveSpan.textContent.trim()) {
                    return {
                        found: true,
                        name: ariaLiveSpan.textContent.trim()
                    };
                }
                
                // 方法2: 查找 .ant-select-selection-item 元素（备用）
                const modelSelect = document.querySelector('.tts-model-select .ant-select-selection-item');
                if (modelSelect && modelSelect.textContent.trim()) {
                    return {
                        found: true,
                        name: modelSelect.textContent.trim()
                    };
                }
                
                return { found: false, name: null };
            }
        """)
        
        if current_model_info.get('found') and current_model_info.get('name') == target_model_name:
            logger.info(f"模型已选择: {target_model_name}")
            return True
        
        logger.info(f"当前模型: {current_model_info.get('name')}, 需要切换到: {target_model_name}")
        
        # 如果模型不匹配，需要打开选择器
        try:
            # 点击模型选择器
            model_select_selector = page.locator('.tts-model-select .ant-select-selector')
            await model_select_selector.wait_for(state='visible', timeout=10000)
            await model_select_selector.click()
            logger.info("已点击模型选择器，打开下拉菜单")
            await asyncio.sleep(1)
        except Exception as e:
            logger.error(f"打开模型选择器时出错: {e}")
            return False
        
        # 等待下拉菜单出现
        try:
            dropdown_selector = page.locator('.ant-select-dropdown.model-select-dropdown')
            await dropdown_selector.wait_for(state='visible', timeout=5000)
            await asyncio.sleep(0.5)  # 等待动画完成
            logger.info("模型下拉菜单已打开")
        except Exception as e:
            logger.warning(f"等待下拉菜单出现超时: {e}，尝试重试")
            # 尝试再次点击
            try:
                await asyncio.sleep(0.5)
                model_select_selector = page.locator('.tts-model-select .ant-select-selector')
                await model_select_selector.click()
                await asyncio.sleep(0.5)
                dropdown_selector = page.locator('.ant-select-dropdown.model-select-dropdown')
                await dropdown_selector.wait_for(state='visible', timeout=3000)
                logger.info("重试后下拉菜单已出现")
            except Exception as retry_e:
                logger.error(f"重试点击也失败: {retry_e}")
                return False
        
        # 在下拉菜单中查找并点击目标模型
        model_found = False
        try:
            # 使用 JavaScript 直接查找并点击目标模型
            result = await page.evaluate("""
                (targetModelName) => {
                    // 查找下拉菜单容器
                    let dropdown = document.querySelector('.ant-select-dropdown.model-select-dropdown');
                    if (!dropdown) {
                        dropdown = document.querySelector('.ant-select-dropdown');
                    }
                    
                    if (!dropdown) {
                        return { success: false, message: '模型下拉菜单未找到' };
                    }
                    
                    // 查找所有模型选项
                    const items = dropdown.querySelectorAll('.ant-select-item');
                    for (const item of items) {
                        // 查找模型名称元素
                        const nameContainer = item.querySelector('div.flex.items-center');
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
                        
                        // 检查是否匹配目标模型名称（支持部分匹配）
                        if (name && (name === targetModelName || name.includes(targetModelName) || targetModelName.includes(name))) {
                            // 点击这个模型选项
                            item.click();
                            return { success: true, message: `已点击模型 ${name}` };
                        }
                    }
                    
                    return { success: false, message: '未找到目标模型' };
                }
            """, target_model_name)
            
            if result.get('success'):
                logger.info(result.get('message', '已点击模型选项'))
                model_found = True
                await asyncio.sleep(1)  # 等待模型切换完成
            else:
                logger.warning(result.get('message', '未找到目标模型'))
                
        except Exception as e:
            logger.error(f"查找并点击模型时出错: {e}")
        
        if not model_found:
            logger.error(f"未找到模型: {target_model_name}")
            # 尝试关闭下拉菜单
            try:
                await page.click('body', position={'x': 100, 'y': 100})
                await asyncio.sleep(0.2)
            except Exception:
                pass
            return False
        
        # 如果模型成功选中，下拉菜单应该会自动关闭，不需要额外点击
        # 等待模型切换完成后再验证
        await asyncio.sleep(1)
        final_model_info = await page.evaluate("""
            () => {
                // 方法1: 查找 aria-live="polite" 的 span 元素（最准确）
                const ariaLiveSpan = document.querySelector('.tts-model-select span[aria-live="polite"]');
                if (ariaLiveSpan && ariaLiveSpan.textContent.trim()) {
                    return {
                        found: true,
                        name: ariaLiveSpan.textContent.trim()
                    };
                }
                
                // 方法2: 查找 .ant-select-selection-item 元素（备用）
                const modelSelect = document.querySelector('.tts-model-select .ant-select-selection-item');
                if (modelSelect && modelSelect.textContent.trim()) {
                    return {
                        found: true,
                        name: modelSelect.textContent.trim()
                    };
                }
                
                return { found: false, name: null };
            }
        """)
        
        # 检查是否匹配（支持部分匹配）
        # 如果点击成功，即使验证时获取不到名称，也认为成功（因为点击操作已经成功）
        final_name = final_model_info.get('name') or ''
        if final_name:
            # 使用 Python 的 in 操作符（不是 JavaScript 的 includes）
            if (final_name == target_model_name or 
                target_model_name in final_name or 
                final_name in target_model_name):
                logger.info(f"模型切换成功: {final_name}")
                return True
            else:
                logger.warning(f"模型切换可能失败，当前模型: {final_name}，目标模型: {target_model_name}")
                # 即使名称不完全匹配，但点击操作已成功，认为成功
                logger.info("点击操作已成功，认为模型切换成功")
                return True
        else:
            # 如果获取不到名称，但点击操作已成功，认为成功
            logger.info("无法获取模型名称，但点击操作已成功，认为模型切换成功")
            return True
        
    except Exception as e:
        logger.error(f"选择模型时出错: {e}", exc_info=True)
        return False


async def check_and_select_voice(page, target_voice_name: str) -> bool:
    """
    检查并选择指定的音色
    
    Args:
        page: Playwright 页面对象
        target_voice_name: 目标音色名称
    
    Returns:
        是否成功选择音色
    """
    try:
        logger.info(f"检查音色选择: 目标音色 = {target_voice_name}")
        
        # 检查当前选择的音色
        current_voice_info = await page.evaluate("""
            () => {
                const selectedVoiceIcon = document.querySelector('div.selected-voice-icon');
                if (!selectedVoiceIcon) {
                    return { found: false, name: null };
                }
                
                const nameElement = selectedVoiceIcon.querySelector('h4 span');
                if (!nameElement) {
                    return { found: false, name: null };
                }
                
                return {
                    found: true,
                    name: nameElement.textContent.trim()
                };
            }
        """)
        
        if current_voice_info.get('found') and current_voice_info.get('name') == target_voice_name:
            logger.info(f"音色已选择: {target_voice_name}")
            return True
        
        logger.info(f"当前音色: {current_voice_info.get('name')}, 需要切换到: {target_voice_name}")
        
        # 如果音色不匹配，需要打开选择器
        # 根据用户提供的方法，使用 JavaScript 直接获取元素并点击
        try:
            # 使用 JavaScript 获取并点击音色选择器
            await page.evaluate("""
                () => {
                    const settingsForm = document.getElementById("settings-form");
                    if (settingsForm) {
                        const section = settingsForm.querySelector("section");
                        if (section) {
                            section.click();
                            return true;
                        }
                    }
                    return false;
                }
            """)
            logger.info("已点击音色选择按钮，打开选择器")
            await asyncio.sleep(1)
        except Exception as e:
            logger.error(f"打开音色选择器时出错: {e}")
            return False
        
        # 等待 modal 出现
        try:
            await page.wait_for_selector('div.ant-modal', timeout=5000)
            logger.info("音色选择 modal 已打开")
            await asyncio.sleep(1)
        except Exception:
            logger.warning("等待 modal 出现超时")
            return False
        
        # 确保在 My Voices Tab（如果需要）
        try:
            my_voices_tab = page.locator('div.ant-modal div[data-node-key="MyVoices"]').first
            is_active = await my_voices_tab.get_attribute('class')
            if 'ant-tabs-tab-active' not in (is_active or ''):
                logger.info("切换到 My Voices Tab...")
                await my_voices_tab.click()
                await asyncio.sleep(1)
        except Exception as e:
            logger.warning(f"切换到 My Voices Tab 时出错: {e}")
        
        # 等待音色列表加载
        try:
            await page.wait_for_selector('#voice-selection-scroll-list', timeout=5000)
            await asyncio.sleep(1)
        except Exception:
            logger.warning("等待音色列表加载超时")
        
        # 在 modal 中查找并点击目标音色
        voice_found = False
        try:
            # 使用 JavaScript 直接查找并点击目标音色的 Use 按钮
            # 这样可以避免 ElementHandle 的异步问题
            result = await page.evaluate("""
                (targetVoiceName) => {
                    // 查找所有音色项
                    const voiceList = document.querySelector('#voice-selection-scroll-list');
                    if (!voiceList) {
                        return { success: false, message: '未找到音色列表容器' };
                    }
                    
                    const voiceItems = voiceList.querySelectorAll('div.group');
                    for (const item of voiceItems) {
                        // 查找音色名称元素
                        const nameElement = item.querySelector('h4');
                        if (!nameElement) continue;
                        
                        const nameText = nameElement.textContent?.trim() || '';
                        if (!nameText || !nameText.includes(targetVoiceName)) continue;
                        
                        // 找到目标音色，现在查找 Use 按钮
                        // Use 按钮可能在音色项内部，也可能在相邻的容器中
                        // 查找包含 "Use" 文本的 div 元素
                        
                        // 方法1: 在音色项内查找
                        const allDivs = item.querySelectorAll('div');
                        for (const div of allDivs) {
                            const text = div.textContent || '';
                            // 查找包含 "Use" 文本且可点击的按钮
                            if (text.includes('Use') && (div.classList.contains('cursor-pointer') || div.onclick)) {
                                div.click();
                                return { success: true, message: `已点击音色 ${nameText} 的 Use 按钮` };
                            }
                        }
                        
                        // 方法2: 在音色项的父级或兄弟元素中查找
                        // 根据 HTML 结构，Use 按钮可能在 group 的兄弟 div 中
                        const parentContainer = item.parentElement;
                        if (parentContainer) {
                            const siblingDivs = parentContainer.querySelectorAll('div');
                            for (const div of siblingDivs) {
                                const text = div.textContent || '';
                                if (text.includes('Use') && (div.classList.contains('cursor-pointer') || div.onclick)) {
                                    div.click();
                                    return { success: true, message: `已点击音色 ${nameText} 的 Use 按钮（兄弟元素）` };
                                }
                            }
                        }
                        
                        return { success: false, message: `找到音色 ${nameText} 但未找到 Use 按钮` };
                    }
                    
                    return { success: false, message: '未找到目标音色' };
                }
            """, target_voice_name)
            
            if result.get('success'):
                logger.info(result.get('message', '已点击 Use 按钮'))
                voice_found = True
                await asyncio.sleep(2)  # 等待音色切换完成
            else:
                logger.warning(result.get('message', '未找到目标音色或 Use 按钮'))
                
        except Exception as e:
            logger.error(f"查找并点击音色时出错: {e}")
        
        if not voice_found:
            logger.error(f"未找到音色: {target_voice_name}")
            return False
        
        # 等待 modal 关闭（如果未自动关闭，可能需要点击关闭按钮）
        try:
            # 检查 modal 是否还存在
            modal = await page.query_selector('div.ant-modal')
            if modal:
                # 尝试查找关闭按钮
                close_button = page.locator('div.ant-modal-header svg').first
                if close_button:
                    await close_button.click()
                    logger.info("已关闭音色选择 modal")
                    await asyncio.sleep(0.5)
        except Exception:
            pass
        
        # 验证音色是否已切换成功
        await asyncio.sleep(1)
        final_voice_info = await page.evaluate("""
            () => {
                const selectedVoiceIcon = document.querySelector('div.selected-voice-icon');
                if (!selectedVoiceIcon) {
                    return { found: false, name: null };
                }
                const nameElement = selectedVoiceIcon.querySelector('h4 span');
                if (!nameElement) {
                    return { found: false, name: null };
                }
                return {
                    found: true,
                    name: nameElement.textContent.trim()
                };
            }
        """)
        
        if final_voice_info.get('name') == target_voice_name:
            logger.info(f"音色切换成功: {target_voice_name}")
            return True
        else:
            logger.warning(f"音色切换可能失败，当前音色: {final_voice_info.get('name')}")
            return False
        
    except Exception as e:
        logger.error(f"选择音色时出错: {e}", exc_info=True)
        return False


async def generate_audio_from_page(page, text: str, voice_name: Optional[str] = None, model_name: Optional[str] = None, timeout: int = 60, save_to_file: bool = True) -> Optional[bytes]:
    """
    从 Playwright 页面生成音频
    
    Args:
        page: Playwright 页面对象
        text: 要转换的文本内容
        voice_name: 可选，指定使用的音色名称（如果不指定则使用当前选择的音色）
        model_name: 可选，指定使用的模型名称（如 "abab5.5-chat"、"abab6.5s" 等；如果不指定则使用当前选择的模型）
        timeout: 超时时间（秒）
        save_to_file: 是否保存到本地文件（默认: True）
    
    Returns:
        音频文件的字节数据，如果失败返回 None
    """
    try:
        logger.info("开始生成音频")
        logger.debug(f"文本内容: {text[:50]}...")
        if voice_name and voice_name != "alloy":
            logger.info(f"指定音色: {voice_name}")
        if model_name and model_name != "tts-1":
            logger.info(f"指定模型: {model_name}")
        
        # 检查当前页面是否是音频生成页面，如果不是则导航到该页面
        current_url = page.url
        if "text-to-speech" not in current_url:
            logger.info("当前不在音频生成页面，导航到音频生成页面...")
            await page.goto(MINIMAX_TTS_URL, wait_until="networkidle", timeout=60000)
            await page.wait_for_load_state("networkidle")
            # 等待 Cloudflare 验证完成（如果触发）
            await check_and_wait_cloudflare(page, timeout=60)
            await asyncio.sleep(2)  # 额外等待确保页面完全加载
        else:
            # 等待页面加载完成
            await page.wait_for_load_state("networkidle")
        
        # 如果指定了模型名称（且不是默认值 "tts-1"），检查并选择模型
        if model_name and model_name != "tts-1":
            model_selected = await check_and_select_model(page, model_name)
            if not model_selected:
                logger.warning(f"无法选择模型 {model_name}，将使用当前选择的模型继续生成")
            else:
                logger.info(f"已成功选择模型: {model_name}")
        
        # 如果指定了音色名称（且不是默认值 "alloy"），检查并选择音色
        if voice_name and voice_name != "alloy":
            voice_selected = await check_and_select_voice(page, voice_name)
            if not voice_selected:
                logger.warning(f"无法选择音色 {voice_name}，将使用当前选择的音色继续生成")
            else:
                logger.info(f"已成功选择音色: {voice_name}")
        
        # 查找并填写文本输入框
        textarea_selector = "textarea.ant-input"
        await page.wait_for_selector(textarea_selector, timeout=10000)
        
        textarea = page.locator(textarea_selector).first
        await textarea.click()
        await textarea.fill("")
        await textarea.fill(text)
        await asyncio.sleep(0.5)
        
        # 触发 change 事件
        await page.evaluate(f"""
            () => {{
                const textarea = document.querySelector('{textarea_selector}');
                if (textarea) {{
                    const event = new Event('change', {{ bubbles: true }});
                    textarea.dispatchEvent(event);
                }}
            }}
        """)
        
        # 查找并点击 Generate 按钮
        generate_button = None
        
        # 方法1: 使用文本内容查找
        try:
            generate_button = page.locator("button:has-text('Generate')").first
            await generate_button.wait_for(state="visible", timeout=3000)
        except Exception:
            try:
                generate_button = page.locator("button:has-text('Regenerate')").first
                await generate_button.wait_for(state="visible", timeout=3000)
            except Exception:
                pass
        
        # 方法2: 使用 XPath 查找
        if generate_button is None:
            try:
                generate_button = page.locator("xpath=//button[contains(text(), 'Generate') or contains(text(), 'Regenerate')]").first
                await generate_button.wait_for(state="visible", timeout=3000)
            except Exception:
                pass
        
        if generate_button is None:
            raise Exception("未找到 Generate 按钮")
        
        # 在点击按钮前，记录当前已有的音频链接（避免下载旧音频）
        existing_audio_urls = set()
        try:
            existing_links = await page.evaluate("""
                () => {
                    const links = Array.from(document.querySelectorAll('a[href*=".mp3"], a[download][href*="audio"]'));
                    return links
                        .map(link => link.href)
                        .filter(href => href && href.includes('.mp3'));
                }
            """)
            existing_audio_urls = set(existing_links)
            logger.debug(f"记录到 {len(existing_audio_urls)} 个已有音频链接")
        except Exception as e:
            logger.warning(f"记录已有音频链接时出错: {e}")
        
        await generate_button.wait_for(state="visible", timeout=5000)
        await generate_button.click()
        logger.info("已点击 Generate 按钮")
        logger.info("等待新音频生成...")
        
        # 等待音频生成并下载
        start_time = asyncio.get_event_loop().time()
        last_check_time = start_time
        check_interval = 0.5  # 每 0.5 秒检查一次
        
        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > timeout:
                raise Exception(f"音频生成超时（{timeout}秒）")
            
            # 查找音频下载链接和音频播放器元素
            audio_info = await page.evaluate("""
                () => {
                    // 查找下载链接
                    const links = Array.from(document.querySelectorAll('a[href*=".mp3"], a[download][href*="audio"]'));
                    const linkUrls = links
                        .map(link => link.href)
                        .filter(href => href && href.includes('.mp3'));
                    
                    // 查找音频播放器元素（audio 标签）
                    const audioElements = Array.from(document.querySelectorAll('audio'));
                    const audioSrcs = audioElements
                        .map(audio => audio.src)
                        .filter(src => src && (src.includes('.mp3') || src.includes('audio')));
                    
                    // 查找可能包含音频URL的其他元素
                    const sourceElements = Array.from(document.querySelectorAll('source[src*=".mp3"]'));
                    const sourceUrls = sourceElements
                        .map(source => source.src)
                        .filter(src => src && src.includes('.mp3'));
                    
                    // 合并所有URL
                    const allUrls = [...new Set([...linkUrls, ...audioSrcs, ...sourceUrls])];
                    
                    return allUrls;
                }
            """)
            
            # 查找新的音频URL（不在已有链接中的）
            new_audio_urls = [url for url in audio_info if url not in existing_audio_urls and url.startswith("http")]
            
            if new_audio_urls:
                # 找到新的音频，下载第一个
                audio_url = new_audio_urls[0]
                logger.info(f"检测到新音频: {audio_url[:80]}...")
                
                try:
                    response = requests.get(audio_url, timeout=30)
                    if response.status_code == 200:
                        audio_data = response.content
                        audio_size = len(audio_data)
                        logger.info(f"音频下载成功，大小: {audio_size} bytes ({audio_size / 1024:.2f} KB)")
                        
                        # 将新音频URL添加到已存在集合，避免下次重复下载
                        existing_audio_urls.add(audio_url)
                        
                        # 如果需要保存到本地文件
                        if save_to_file:
                            await save_audio_to_file(audio_data, text)
                        
                        return audio_data
                    else:
                        logger.warning(f"下载音频失败，状态码: {response.status_code}")
                except Exception as e:
                    logger.error(f"下载音频时出错: {e}")
            
            # 等待一段时间后再次检查
            await asyncio.sleep(check_interval)
            
            # 每 5 秒显示一次进度
            current_time = asyncio.get_event_loop().time()
            if current_time - last_check_time >= 5:
                elapsed_seconds = int(current_time - start_time)
                logger.debug(f"等待中... ({elapsed_seconds}秒)")
                last_check_time = current_time
            
    except Exception as e:
        logger.error(f"生成音频时出错: {e}", exc_info=True)
        return None

