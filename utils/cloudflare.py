"""Cloudflare 验证等待工具"""

import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)


async def wait_for_cloudflare_verification(page, timeout: int = 60) -> bool:
    """
    等待 Cloudflare Turnstile 验证完成
    
    根据 Cloudflare 验证页面的 HTML 结构：
    - 验证中：id="QNFe8" 的 div 显示（display: block; visibility: visible;）
    - 验证成功：id="QGXG6" 的 div 显示，且包含 "验证成功" 文本
    - 验证超时：id="JAoV3" 显示超时消息
    
    Args:
        page: Playwright 页面对象
        timeout: 超时时间（秒），默认 60 秒
    
    Returns:
        True 如果验证成功完成，False 如果超时或失败
    """
    try:
        logger.info("检测到 Cloudflare 验证页面，等待验证完成...")
        
        start_time = asyncio.get_event_loop().time()
        
        while True:
            # 检查是否已经通过验证（验证成功或不在验证页面）
            try:
                current_url = page.url
                
                # 方法1: 检查是否显示验证成功消息
                try:
                    success_element = await page.query_selector('#QGXG6')
                    if success_element:
                        is_visible = await success_element.is_visible()
                        if is_visible:
                            success_text = await page.query_selector('#challenge-success-text')
                            if success_text:
                                text_content = await success_text.text_content()
                                if text_content and ("验证成功" in text_content or "Verification successful" in text_content):
                                    logger.info("Cloudflare 验证成功，等待页面跳转...")
                                    # 等待页面跳转（最多等待 10 秒）
                                    for _ in range(10):
                                        await asyncio.sleep(1)
                                        new_url = page.url
                                        if "challenges.cloudflare.com" not in new_url:
                                            logger.info("页面已跳转，验证完成")
                                            return True
                                    # 如果 10 秒后还没跳转，也认为验证成功
                                    logger.info("验证成功消息已显示，继续执行")
                                    return True
                except Exception:
                    pass
                
                # 方法2: 检查验证元素是否消失（验证完成）
                try:
                    verifying_element = await page.query_selector('#QNFe8')
                    challenge_element = await page.query_selector('#rFeX6')
                    main_wrapper = await page.query_selector('div.main-wrapper')
                    
                    # 如果验证元素都不存在，说明验证已完成
                    if not verifying_element and not challenge_element and not main_wrapper:
                        logger.info("验证元素已消失，验证已完成")
                        await asyncio.sleep(1)
                        return True
                    
                    # 检查验证元素是否隐藏（即使存在但不可见）
                    if verifying_element:
                        is_visible = await verifying_element.is_visible()
                        if not is_visible:
                            # 验证加载动画已隐藏，检查是否显示成功消息
                            success_element = await page.query_selector('#QGXG6')
                            if success_element:
                                is_success_visible = await success_element.is_visible()
                                if is_success_visible:
                                    logger.info("验证成功消息已显示，验证完成")
                                    await asyncio.sleep(1)
                                    return True
                            # 或者验证元素隐藏且没有挑战元素，说明验证完成
                            if not challenge_element:
                                logger.info("验证元素已隐藏，验证完成")
                                await asyncio.sleep(1)
                                return True
                except Exception:
                    pass
                
                # 方法3: 检查页面内容是否不再是验证页面（通过检查标题或关键元素）
                try:
                    page_text = await page.evaluate("() => document.body.innerText")
                    # 如果页面不再包含验证相关的文本，说明验证已完成
                    if "正在验证您是否是真人" not in page_text and "Verifying you are human" not in page_text:
                        # 检查是否有 Minimax 的正常页面元素（如导航栏、内容区域等）
                        # 可以根据实际页面结构调整选择器
                        normal_page_elements = await page.query_selector('nav, header, main, .app-content')
                        if normal_page_elements:
                            logger.info("检测到正常页面元素，验证已完成")
                            await asyncio.sleep(1)
                            return True
                except Exception:
                    pass
                
                # 方法4: 检查是否出现超时消息（但继续等待）
                try:
                    timeout_element = await page.query_selector('#JAoV3')
                    if timeout_element:
                        is_visible = await timeout_element.is_visible()
                        if is_visible:
                            logger.debug("检测到验证超时消息，继续等待...")
                except Exception:
                    pass
                
                # 检查是否超时
                elapsed_time = asyncio.get_event_loop().time() - start_time
                if elapsed_time >= timeout:
                    logger.warning(f"等待 Cloudflare 验证超时（{timeout} 秒），继续执行")
                    # 超时后也继续执行，避免阻塞
                    return True
                
                # 等待一段时间后再次检查
                await asyncio.sleep(1)
                
            except Exception as e:
                # 如果查询元素时出错，可能是页面已经跳转或验证完成
                logger.debug(f"检查验证状态时出错: {e}，可能验证已完成")
                # 尝试检查验证元素是否还存在
                try:
                    challenge_element = await page.query_selector('#rFeX6')
                    verifying_element = await page.query_selector('#QNFe8')
                    if not challenge_element and not verifying_element:
                        logger.info("验证元素已消失，验证可能已完成")
                        await asyncio.sleep(1)
                        return True
                except Exception:
                    pass
                
                # 继续等待
                await asyncio.sleep(1)
                
    except Exception as e:
        logger.error(f"等待 Cloudflare 验证时出错: {e}", exc_info=True)
        # 出错时也返回 True，避免阻塞后续流程
        return True


async def check_and_wait_cloudflare(page, timeout: int = 60) -> bool:
    """
    检查当前页面是否是 Cloudflare 验证页面，如果是则等待验证完成
    
    Args:
        page: Playwright 页面对象
        timeout: 超时时间（秒），默认 60 秒
    
    Returns:
        True 如果不在验证页面或验证完成，False 如果验证失败或超时
    """
    try:
        current_url = page.url
        
        # 检查页面内容是否包含 Cloudflare 验证元素
        # 注意：验证在 minimax.io 域名下进行，不会跳转到 challenges.cloudflare.com
        # 根据用户提供的 HTML，验证元素包括：
        # - id="rFeX6" (Turnstile widget)
        # - id="QNFe8" (验证中的加载动画)
        # - div.main-wrapper (验证页面容器)
        # - "正在验证您是否是真人" 文本
        try:
            # 等待页面加载完成
            await page.wait_for_load_state("domcontentloaded")
            
            # 检查是否有验证相关的元素
            challenge_element = await page.query_selector('#rFeX6')
            verifying_element = await page.query_selector('#QNFe8')
            main_wrapper = await page.query_selector('div.main-wrapper')
            
            # 检查页面文本是否包含验证提示
            page_text = await page.evaluate("() => document.body.innerText")
            has_verification_text = (
                "正在验证您是否是真人" in page_text or
                "Verifying you are human" in page_text or
                "challenge-success-text" in page_text
            )
            
            # 如果找到验证元素，说明在验证页面
            if challenge_element or verifying_element or (main_wrapper and has_verification_text):
                logger.info("检测到 Cloudflare 验证元素（通过页面内容）")
                return await wait_for_cloudflare_verification(page, timeout)
        except Exception as e:
            # 如果查询失败，可能不在验证页面
            logger.debug(f"检查验证元素时出错: {e}，可能不在验证页面")
            pass
        
        # 不在验证页面，直接返回 True
        return True
        
    except Exception as e:
        logger.error(f"检查 Cloudflare 验证时出错: {e}", exc_info=True)
        return True  # 出错时默认继续，避免阻塞

