"""Minimax Audio API - 使用 Camoufox 访问文本转语音服务"""

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from camoufox import AsyncCamoufox

# ==================== 日志配置 ====================

# 配置日志格式
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# 创建日志记录器
logger = logging.getLogger(__name__)


# 操作日志文件路径
LOG_FILE = Path("operation_log.json")

# 浏览器用户数据目录（用于持久化上下文）
# 持久化上下文会自动保存和恢复所有浏览器状态（cookies、localStorage、sessionStorage等）
USER_DATA_DIR = Path("browser_profile")

# 音频保存目录
AUDIO_OUTPUT_DIR = Path("audio_output")
AUDIO_OUTPUT_DIR.mkdir(exist_ok=True)


def log_operation(operation_type: str, details: dict):
    """记录用户操作到日志文件"""
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "type": operation_type,
        "details": details
    }
    
    # 读取现有日志
    if LOG_FILE.exists():
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            logs = json.load(f)
    else:
        logs = []
    
    # 添加新日志
    logs.append(log_entry)
    
    # 写入日志文件
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    
    # 同时记录到日志系统
    logger.debug(f"[操作记录] {operation_type}: {json.dumps(details, ensure_ascii=False)}")


async def inject_logger_script(page):
    """注入 JavaScript 代码来监听用户操作"""
    script = """
        (function() {
            // 如果已经注入过，跳过
            if (window._minimaxLoggerInjected) return;
            window._minimaxLoggerInjected = true;
            window._minimaxLogger = window._minimaxLogger || [];
            
            // 监听点击事件
            document.addEventListener('click', function(event) {
                const target = event.target;
                window._minimaxLogger.push({
                    type: 'click',
                    timestamp: new Date().toISOString(),
                    tag: target.tagName,
                    text: target.textContent?.substring(0, 100) || '',
                    id: target.id || null,
                    className: target.className || null
                });
            }, true);
            
            // 监听输入事件
            document.addEventListener('input', function(event) {
                const target = event.target;
                window._minimaxLogger.push({
                    type: 'input',
                    timestamp: new Date().toISOString(),
                    tag: target.tagName,
                    value: target.value?.substring(0, 200) || '',
                    id: target.id || null,
                    className: target.className || null
                });
            }, true);
            
            // 监听表单提交
            document.addEventListener('submit', function(event) {
                const target = event.target;
                window._minimaxLogger.push({
                    type: 'submit',
                    timestamp: new Date().toISOString(),
                    tag: target.tagName,
                    id: target.id || null
                });
            }, true);
            
            // 监听选择变化（下拉框等）
            document.addEventListener('change', function(event) {
                const target = event.target;
                window._minimaxLogger.push({
                    type: 'change',
                    timestamp: new Date().toISOString(),
                    tag: target.tagName,
                    value: target.value?.substring(0, 200) || '',
                    id: target.id || null,
                    className: target.className || null
                });
            }, true);
        })();
    """
    
    # 添加初始化脚本（在页面加载前）
    await page.add_init_script(script)
    
    # 如果页面已经加载，也立即注入
    try:
        await page.evaluate(script)
    except Exception:
        pass  # 页面可能还没加载，忽略错误


async def log_session_info(page):
    """记录登录状态信息（用于日志，实际保存由持久化上下文自动处理）"""
    try:
        is_logged_in, status_info = await check_login_status(page)
        if is_logged_in:
            log_operation("session_detected", {
                "status": "logged_in",
                "reason": status_info.get("reason"),
                "note": "登录状态由持久化上下文自动保存和恢复"
            })
            return True
        return False
    except Exception as e:
        log_operation("session_check_error", {"error": str(e)})
        return False


async def check_login_status(page):
    """检查是否已登录
    
    根据页面元素判断：
    - 登录后：<header id="video-user-component"> 内有 <img> 标签（用户头像）
    - 未登录：<header id="video-user-component"> 内有 "Sign In" 文本
    """
    try:
        # 检查 #video-user-component 元素
        login_status = await page.evaluate("""
            () => {
                const userComponent = document.querySelector('#video-user-component');
                if (!userComponent) {
                    return { is_logged_in: false, reason: 'user_component_not_found' };
                }
                
                // 检查是否有用户头像图片（登录状态）
                const avatarImg = userComponent.querySelector('img[alt*="avatar"]');
                if (avatarImg) {
                    return { 
                        is_logged_in: true, 
                        reason: 'avatar_found',
                        avatar_src: avatarImg.src || null
                    };
                }
                
                // 检查是否有 "Sign In" 按钮（未登录状态）
                const signInText = userComponent.textContent || '';
                if (signInText.includes('Sign In') || signInText.includes('登录')) {
                    return { 
                        is_logged_in: false, 
                        reason: 'sign_in_button_found' 
                    };
                }
                
                // 默认认为未登录
                return { 
                    is_logged_in: false, 
                    reason: 'unknown_state' 
                };
            }
        """)
        
        is_logged_in = login_status.get("is_logged_in", False)
        return is_logged_in, login_status
    except Exception as e:
        logger.warning(f"检查登录状态时出错: {e}")
        return False, {"error": str(e)}


async def setup_page_listeners(page):
    """设置页面事件监听器，记录用户操作"""
    
    # 注入 JavaScript 监听器
    await inject_logger_script(page)
    
    # 监听登录状态变化（用于日志记录，实际保存由持久化上下文自动处理）
    async def check_and_log_session():
        """定期检查登录状态并记录（持久化上下文会自动保存）"""
        last_login_status = False
        
        while True:
            try:
                if not page.is_closed():
                    is_logged_in, status_info = await check_login_status(page)
                    
                    # 如果从未登录变为已登录，记录日志
                    if is_logged_in and not last_login_status:
                        logger.info("检测到登录状态")
                        logger.info("持久化上下文将自动保存登录状态")
                        await log_session_info(page)
                        last_login_status = True
                    elif not is_logged_in:
                        last_login_status = False
            except Exception:
                pass
            
            await asyncio.sleep(5)  # 每 5 秒检查一次
    
    # 启动登录状态检查任务
    asyncio.create_task(check_and_log_session())
    
    # 监听导航事件
    def on_navigation(frame):
        log_operation("navigation", {"url": frame.url, "title": frame.name})
        # 导航后重新注入脚本（异步任务）
        if frame == page.main_frame:
            async def reinject_after_nav():
                await asyncio.sleep(0.5)  # 等待页面稍微加载
                await inject_logger_script(page)
            asyncio.create_task(reinject_after_nav())
    
    page.on("framenavigated", on_navigation)
    
    # 监听控制台消息
    def on_console(msg):
        log_operation("console", {"type": msg.type, "text": msg.text[:200]})
    
    page.on("console", on_console)
    
    # 监听页面加载
    def on_load():
        log_operation("page_load", {"url": page.url})
    
    page.on("load", on_load)
    
    # 定期检查并记录 JavaScript 日志
    async def check_js_logs():
        while True:
            try:
                logs = await page.evaluate("window._minimaxLogger || []")
                if logs:
                    # 清空日志以便下次检查
                    await page.evaluate("window._minimaxLogger = []")
                    for log in logs:
                        log_operation(log["type"], {
                            "tag": log.get("tag"),
                            "text": log.get("text") or log.get("value"),
                            "id": log.get("id"),
                            "className": log.get("className")
                        })
            except Exception:
                pass
            await asyncio.sleep(0.5)  # 每 0.5 秒检查一次
    
    # 启动日志检查任务
    asyncio.create_task(check_js_logs())
    
    # 监听音频下载链接并自动下载
    async def monitor_audio_downloads():
        """监听页面中的音频下载链接并自动下载"""
        downloaded_urls = set()  # 记录已下载的 URL，避免重复下载
        
        while True:
            try:
                if not page.is_closed():
                    # 查找页面中的音频下载链接
                    audio_links = await page.evaluate("""
                        () => {
                            const links = Array.from(document.querySelectorAll('a[href*=".mp3"], a[download][href*="audio"]'));
                            return links
                                .map(link => ({
                                    href: link.href,
                                    download: link.getAttribute('download'),
                                    text: link.textContent.trim()
                                }))
                                .filter(link => link.href && (link.href.includes('.mp3') || link.download));
                        }
                    """)
                    
                    for link_info in audio_links:
                        audio_url = link_info.get("href")
                        download_filename = link_info.get("download")
                        
                        if audio_url and audio_url not in downloaded_urls and audio_url.startswith("http"):
                            downloaded_urls.add(audio_url)
                            
                            try:
                                # 确定保存文件名
                                if download_filename:
                                    safe_filename = download_filename.replace("\n", "").strip()
                                    if not safe_filename.endswith(".mp3"):
                                        safe_filename += ".mp3"
                                    filename = safe_filename
                                else:
                                    # 从 URL 中提取文件名
                                    filename = audio_url.split("/")[-1].split("?")[0]
                                    if not filename.endswith(".mp3"):
                                        filename = f"audio_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp3"
                                
                                output_path = AUDIO_OUTPUT_DIR / filename
                                
                                # 使用 requests 下载音频
                                import requests
                                logger.info(f"检测到音频下载链接，正在下载...")
                                logger.debug(f"URL: {audio_url[:80]}...")
                                
                                response = requests.get(audio_url, timeout=30)
                                if response.status_code == 200:
                                    with open(output_path, "wb") as f:
                                        f.write(response.content)
                                    logger.info(f"音频已自动下载并保存到: {output_path}")
                                    log_operation("audio_downloaded", {
                                        "url": audio_url,
                                        "filename": filename,
                                        "path": str(output_path)
                                    })
                                else:
                                    logger.warning(f"下载失败，状态码: {response.status_code}")
                                    
                            except ImportError:
                                logger.warning("需要安装 requests 库来自动下载音频")
                                logger.info(f"音频 URL: {audio_url}")
                            except Exception as e:
                                logger.error(f"自动下载音频时出错: {e}")
                                
            except Exception:
                pass
            
            await asyncio.sleep(2)  # 每 2 秒检查一次
    
    # 启动音频下载监听任务
    asyncio.create_task(monitor_audio_downloads())


async def auto_generate_audio(page, text: str = "hello world"):
    """
    自动填写文本并触发生成音频
    
    Args:
        page: Playwright 页面对象
        text: 要转换的文本内容，默认为 "hello world"
    """
    try:
        logger.info("开始自动生成音频...")
        logger.debug(f"文本内容: {text}")
        
        # 等待页面加载完成
        await page.wait_for_load_state("networkidle")
        
        # 查找并填写文本输入框
        textarea_selector = "textarea.ant-input"
        
        logger.debug("查找文本输入框...")
        await page.wait_for_selector(textarea_selector, timeout=10000)
        
        # 清空并输入文本
        textarea = page.locator(textarea_selector).first
        await textarea.click()
        await textarea.fill("")  # 清空
        await textarea.fill(text)
        await asyncio.sleep(0.5)  # 等待输入完成
        
        logger.info("文本已填入")
        
        # 触发 change 事件（模拟用户操作）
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
        logger.debug("查找 Generate 按钮...")
        
        # 根据操作记录，Generate 按钮是 BUTTON，包含文本 "Generate" 或 "Regenerate"
        generate_button = None
        
        # 方法1: 使用文本内容查找
        try:
            generate_button = page.locator("button:has-text('Generate')").first
            await generate_button.wait_for(state="visible", timeout=3000)
            logger.debug("找到按钮（通过文本匹配：Generate）")
        except Exception:
            try:
                generate_button = page.locator("button:has-text('Regenerate')").first
                await generate_button.wait_for(state="visible", timeout=3000)
                logger.debug("找到按钮（通过文本匹配：Regenerate）")
            except Exception:
                pass
        
        # 方法2: 使用 XPath 查找（如果方法1失败）
        if generate_button is None:
            try:
                generate_button = page.locator("xpath=//button[contains(text(), 'Generate') or contains(text(), 'Regenerate')]").first
                await generate_button.wait_for(state="visible", timeout=3000)
                logger.debug("找到按钮（通过 XPath）")
            except Exception:
                pass
        
        # 方法3: 遍历所有按钮查找（备用方法）
        if generate_button is None:
            try:
                buttons = await page.query_selector_all("button")
                for button in buttons:
                    text = await button.text_content()
                    if text and ("Generate" in text or "Regenerate" in text):
                        # 使用 locator 包装元素
                        button_id = await button.get_attribute("data-testid") or ""
                        if button_id:
                            generate_button = page.locator(f"button[data-testid='{button_id}']")
                        else:
                            # 使用文本查找
                            generate_button = page.locator(f"button:has-text('{text.strip()}')").first
                        logger.debug("找到按钮（通过遍历所有按钮）")
                        break
            except Exception as e:
                logger.warning(f"遍历按钮时出错: {e}")
        
        if generate_button is None:
            raise Exception("未找到 Generate 按钮，请检查页面是否已加载完成")
        
        # 确保按钮可见和可点击
        await generate_button.wait_for(state="visible", timeout=5000)
        
        # 点击按钮
        await generate_button.click()
        logger.info("已点击 Generate 按钮")
        logger.info("等待音频生成完成...")
        
        # 等待一段时间让音频生成（音频下载监听器会自动处理）
        await asyncio.sleep(2)
        
        return True
        
    except Exception as e:
        logger.error(f"自动生成音频时出错: {e}", exc_info=True)
        return False


async def check_and_cleanup_browser():
    """检查并清理残留的浏览器进程"""
    try:
        # 检查是否有锁文件（Firefox 使用 lock 文件防止多个实例）
        lock_file = USER_DATA_DIR / "parent.lock"
        if lock_file.exists():
            logger.warning("检测到可能有残留的浏览器进程")
            logger.info("尝试清理...")
            try:
                # 尝试删除锁文件（如果进程已终止）
                lock_file.unlink(missing_ok=True)
                await asyncio.sleep(1)  # 等待一下
                logger.info("清理完成")
            except Exception as e:
                logger.warning(f"清理锁文件失败: {e}")
                logger.info("如果浏览器无法启动，请手动关闭所有浏览器窗口后重试")
    except Exception as e:
        logger.warning(f"检查浏览器状态时出错: {e}")


async def main():
    """主函数：使用 Camoufox 访问 Minimax 文本转语音页面"""
    logger.info("=" * 60)
    logger.info("Minimax Audio API - 浏览器操作记录工具")
    logger.info("=" * 60)
    logger.info(f"操作日志将保存到: {LOG_FILE.absolute()}")
    logger.info("浏览器将保持打开状态，请在浏览器中进行操作")
    logger.info("按 Ctrl+C 退出程序（浏览器将自动关闭）")
    logger.info("=" * 60)
    
    browser_context = None
    browser = None
    page = None
    
    try:
        # 检查并清理残留的浏览器进程
        await check_and_cleanup_browser()
        
        # 创建浏览器实例（使用持久化上下文和反指纹特性）
        # 参考: https://camoufox.com/python/usage/
        browser_context = AsyncCamoufox(
            # 无头模式 - 不显示浏览器窗口（用于调试）
            headless=True,
            
            # 持久化上下文 - 自动保存 cookies 和会话状态
            persistent_context=True,
            user_data_dir=str(USER_DATA_DIR.absolute()),
            
            # 反指纹特性
            os="macos",  # 根据您的系统选择，或使用默认随机选择
            humanize=True,  # 人性化鼠标移动
            locale="zh-CN,en-US",  # 语言设置
            
            # 窗口大小（1024x768）
            window=(1024, 768),
            
            # 禁用 COOP 以允许某些跨域操作（如 Cloudflare Turnstile）
            disable_coop=True,
            i_know_what_im_doing=True,  # 确认知道禁用 COOP 的风险
            
            # 启用缓存以支持页面导航
            enable_cache=True,
        )
        browser = await browser_context.__aenter__()
        
        # 创建新页面
        page = await browser.new_page()
        
        # 设置视口大小为 1024x768
        await page.set_viewport_size({"width": 1024, "height": 768})
        
        # 设置操作监听器
        await setup_page_listeners(page)
        
        # 访问 Minimax 文本转语音页面
        url = "https://www.minimax.io/audio/text-to-speech"
        logger.info(f"正在访问: {url}")
        log_operation("initial_navigation", {"url": url})
        
        await page.goto(url, wait_until="networkidle")
        
        # 等待页面加载完成
        await page.wait_for_load_state("networkidle")
        
        # 持久化上下文会自动保存和恢复所有浏览器状态（cookies、localStorage、sessionStorage等）
        logger.info("检查登录状态...")
        logger.info("持久化上下文会自动保存和恢复登录状态")
        
        # 获取页面标题
        title = await page.title()
        logger.debug(f"页面标题: {title}")
        logger.debug(f"当前 URL: {page.url}")
        
        # 检查初始登录状态
        logger.info("检查当前登录状态...")
        is_logged_in, status_info = await check_login_status(page)
        if is_logged_in:
            logger.info("检测到已登录状态（由持久化上下文自动恢复）")
            if status_info.get("reason") == "avatar_found":
                logger.debug(f"头像: {status_info.get('avatar_src', 'N/A')[:50]}...")
            await log_session_info(page)
        else:
            logger.info(f"未登录 (原因: {status_info.get('reason', 'unknown')})")
            logger.info("请在浏览器中完成登录，持久化上下文会自动保存状态")
        
        logger.info("页面已加载完成！")
        
        # 自动填写文本并触发生成（用于功能调试）
        logger.info("执行自动生成功能测试...")
        await auto_generate_audio(page, "hello world")
        
        logger.info("现在可以在浏览器中操作，所有操作将被记录")
        logger.info(f"操作日志保存在: {LOG_FILE}")
        logger.info(f"音频文件将自动下载到: {AUDIO_OUTPUT_DIR}")
        logger.info("浏览器将保持打开状态，您可以继续操作")
        
        # 保持浏览器打开，等待用户操作
        try:
            while True:
                await asyncio.sleep(1)
                # 检查页面是否仍然存在
                try:
                    if page.is_closed():
                        logger.info("页面已关闭")
                        break
                except Exception:
                    # 页面可能已经关闭或浏览器已断开
                    break
        except KeyboardInterrupt:
            logger.info("收到退出信号，正在保存日志...")
            # 持久化上下文会自动保存登录状态，无需手动保存
            
    except Exception as e:
        logger.error(f"发生错误: {e}", exc_info=True)
        log_operation("error", {"message": str(e)})
    finally:
        logger.info(f"操作日志已保存到: {LOG_FILE.absolute()}")
        
        # 关闭浏览器上下文
        if browser_context:
            try:
                logger.info("正在关闭浏览器...")
                await browser_context.__aexit__(None, None, None)
                logger.info("浏览器已关闭")
            except Exception as e:
                logger.warning(f"关闭浏览器时出错: {e}")
                # 如果关闭失败，可能是因为浏览器已经关闭或进程已终止


if __name__ == "__main__":
    asyncio.run(main())
