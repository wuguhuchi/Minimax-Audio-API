"""音色管理原型开发 - 使用 Camoufox 访问音色克隆页面并记录操作"""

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


# ==================== 配置 ====================

# 操作日志文件路径
LOG_FILE = Path("voice_management_log.json")

# 浏览器用户数据目录（用于持久化上下文）
USER_DATA_DIR = Path("browser_profiles/voice_management")

# 音色克隆页面 URL
VOICE_CLONING_URL = "https://www.minimax.io/audio/voices-cloning"


# ==================== 操作记录功能 ====================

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


# ==================== JavaScript 注入 ====================

async def inject_logger_script(page):
    """注入 JavaScript 代码来监听用户操作"""
    script = """
        (function() {
            // 如果已经注入过，跳过
            if (window._voiceManagementLoggerInjected) return;
            window._voiceManagementLoggerInjected = true;
            window._voiceManagementLogger = window._voiceManagementLogger || [];
            
            // 监听点击事件
            document.addEventListener('click', function(event) {
                const target = event.target;
                window._voiceManagementLogger.push({
                    type: 'click',
                    timestamp: new Date().toISOString(),
                    tag: target.tagName,
                    text: target.textContent?.substring(0, 100) || '',
                    id: target.id || null,
                    className: target.className || null,
                    href: target.href || null,
                    dataAttributes: Object.fromEntries(
                        Array.from(target.attributes)
                            .filter(attr => attr.name.startsWith('data-'))
                            .map(attr => [attr.name, attr.value])
                    )
                });
            }, true);
            
            // 监听输入事件
            document.addEventListener('input', function(event) {
                const target = event.target;
                window._voiceManagementLogger.push({
                    type: 'input',
                    timestamp: new Date().toISOString(),
                    tag: target.tagName,
                    value: target.value?.substring(0, 200) || '',
                    id: target.id || null,
                    className: target.className || null
                });
            }, true);
            
            // 监听文件上传
            document.addEventListener('change', function(event) {
                const target = event.target;
                if (target.type === 'file') {
                    window._voiceManagementLogger.push({
                        type: 'file_upload',
                        timestamp: new Date().toISOString(),
                        tag: target.tagName,
                        id: target.id || null,
                        className: target.className || null,
                        fileName: target.files?.[0]?.name || null,
                        fileSize: target.files?.[0]?.size || null,
                        fileType: target.files?.[0]?.type || null
                    });
                } else {
                    window._voiceManagementLogger.push({
                        type: 'change',
                        timestamp: new Date().toISOString(),
                        tag: target.tagName,
                        value: target.value?.substring(0, 200) || '',
                        id: target.id || null,
                        className: target.className || null
                    });
                }
            }, true);
            
            // 监听表单提交
            document.addEventListener('submit', function(event) {
                const target = event.target;
                window._voiceManagementLogger.push({
                    type: 'submit',
                    timestamp: new Date().toISOString(),
                    tag: target.tagName,
                    id: target.id || null,
                    action: target.action || null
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


# ==================== 页面监听器设置 ====================

async def setup_page_listeners(page):
    """设置页面事件监听器，记录用户操作"""
    
    # 注入 JavaScript 监听器
    await inject_logger_script(page)
    
    # 监听导航事件
    def on_navigation(frame):
        log_operation("navigation", {"url": frame.url, "title": frame.name})
        # 导航后重新注入脚本（异步任务）
        if frame == page.main_frame:
            async def reinject_after_nav():
                await asyncio.sleep(0.5)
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
                if page.is_closed():
                    break
                logs = await page.evaluate("window._voiceManagementLogger || []")
                if logs:
                    # 清空日志以便下次检查
                    await page.evaluate("window._voiceManagementLogger = []")
                    for log in logs:
                        log_operation(log["type"], {
                            "tag": log.get("tag"),
                            "text": log.get("text") or log.get("value"),
                            "id": log.get("id"),
                            "className": log.get("className"),
                            "href": log.get("href"),
                            "dataAttributes": log.get("dataAttributes"),
                            "fileName": log.get("fileName"),
                            "fileSize": log.get("fileSize"),
                            "fileType": log.get("fileType")
                        })
            except Exception:
                pass
            await asyncio.sleep(0.5)  # 每 0.5 秒检查一次
    
    # 启动日志检查任务
    asyncio.create_task(check_js_logs())
    
    # 监听音色相关元素变化
    async def monitor_voice_elements():
        """监听页面中的音色元素变化"""
        last_voice_count = 0
        
        while True:
            try:
                if page.is_closed():
                    break
                    
                # 查找音色列表元素
                voice_elements = await page.evaluate("""
                    () => {
                        // 查找可能的音色卡片、列表项等
                        const voiceCards = Array.from(document.querySelectorAll(
                            '[class*="voice"], [class*="Voice"], [id*="voice"], [id*="Voice"]'
                        ));
                        
                        // 查找音色名称和相关信息
                        const voiceInfo = voiceCards.map(card => ({
                            id: card.id || null,
                            className: card.className || null,
                            text: card.textContent?.substring(0, 200) || null,
                            dataAttributes: Object.fromEntries(
                                Array.from(card.attributes)
                                    .filter(attr => attr.name.startsWith('data-'))
                                    .map(attr => [attr.name, attr.value])
                            )
                        }));
                        
                        return {
                            count: voiceInfo.length,
                            voices: voiceInfo
                        };
                    }
                """)
                
                current_count = voice_elements.get("count", 0)
                if current_count != last_voice_count:
                    log_operation("voice_list_changed", {
                        "count": current_count,
                        "previous_count": last_voice_count,
                        "voices": voice_elements.get("voices", [])
                    })
                    last_voice_count = current_count
                    
            except Exception:
                pass
            await asyncio.sleep(2)  # 每 2 秒检查一次
    
    # 启动音色元素监听任务
    asyncio.create_task(monitor_voice_elements())


# ==================== 浏览器清理 ====================

async def check_and_cleanup_browser():
    """检查并清理残留的浏览器进程"""
    try:
        lock_file = USER_DATA_DIR / "parent.lock"
        if lock_file.exists():
            logger.warning("检测到可能有残留的浏览器进程")
            logger.info("尝试清理...")
            try:
                lock_file.unlink(missing_ok=True)
                await asyncio.sleep(1)
                logger.info("清理完成")
            except Exception as e:
                logger.warning(f"清理锁文件失败: {e}")
                logger.info("如果浏览器无法启动，请手动关闭所有浏览器窗口后重试")
    except Exception as e:
        logger.warning(f"检查浏览器状态时出错: {e}")


# ==================== 主函数 ====================

async def main():
    """主函数：使用 Camoufox 访问音色克隆页面并记录操作"""
    logger.info("=" * 60)
    logger.info("音色管理原型开发工具")
    logger.info("=" * 60)
    logger.info(f"操作日志将保存到: {LOG_FILE.absolute()}")
    logger.info(f"目标页面: {VOICE_CLONING_URL}")
    logger.info("浏览器将保持打开状态，请在浏览器中进行操作")
    logger.info("按 Ctrl+C 退出程序（浏览器将自动关闭）")
    logger.info("=" * 60)
    
    browser_context = None
    browser = None
    page = None
    
    try:
        # 检查并清理残留的浏览器进程
        await check_and_cleanup_browser()
        
        # 确保用户数据目录存在
        USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
        
        # 创建浏览器实例（使用持久化上下文和反指纹特性）
        # Media & Audio 指纹伪装配置
        # 参考: https://camoufox.com/fingerprint/media-audio/
        fingerprint_config = {
            "mediaDevices:enabled": True,  # 启用媒体设备伪装
            "mediaDevices:micros": 3,      # 麦克风数量（默认3）
            "mediaDevices:webcams": 1,      # 摄像头数量（默认1）
            "mediaDevices:speakers": 1,    # 扬声器数量（默认1）
        }
        
        browser_context = AsyncCamoufox(
            # 无头模式 - 不显示浏览器窗口（用于调试时改为 False）
            headless=False,
            
            # 持久化上下文 - 自动保存 cookies 和会话状态
            persistent_context=True,
            user_data_dir=str(USER_DATA_DIR.absolute()),
            
            # 反指纹特性
            os="macos",
            humanize=True,  # 人性化鼠标移动
            locale="zh-CN,en-US",  # 语言设置
            
            # 窗口大小（1024x768）
            window=(1024, 768),
            
            # 禁用 COOP 以允许某些跨域操作
            disable_coop=True,
            i_know_what_im_doing=True,
            
            # 启用缓存以支持页面导航
            enable_cache=True,
            
            # Media & Audio 指纹伪装配置
            config=fingerprint_config,
        )
        browser = await browser_context.__aenter__()
        
        # 创建新页面
        page = await browser.new_page()
        
        # 设置视口大小
        await page.set_viewport_size({"width": 1024, "height": 768})
        
        # 设置操作监听器
        await setup_page_listeners(page)
        
        # 访问音色克隆页面
        logger.info(f"正在访问: {VOICE_CLONING_URL}")
        log_operation("initial_navigation", {"url": VOICE_CLONING_URL})
        
        await page.goto(VOICE_CLONING_URL, wait_until="networkidle", timeout=60000)
        
        # 等待页面加载完成
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(2)  # 额外等待 2 秒确保页面完全加载
        
        # 获取页面信息
        title = await page.title()
        logger.info(f"页面标题: {title}")
        logger.info(f"当前 URL: {page.url}")
        
        # 记录页面结构信息（用于分析）
        page_structure = await page.evaluate("""
            () => {
                // 查找关键的按钮、输入框等元素
                const buttons = Array.from(document.querySelectorAll('button'));
                const inputs = Array.from(document.querySelectorAll('input, textarea'));
                const fileInputs = Array.from(document.querySelectorAll('input[type="file"]'));
                
                return {
                    buttons: buttons.map(btn => ({
                        text: btn.textContent?.trim() || '',
                        id: btn.id || null,
                        className: btn.className || null
                    })).slice(0, 20),  // 只取前20个
                    inputs: inputs.map(inp => ({
                        type: inp.type || inp.tagName,
                        id: inp.id || null,
                        className: inp.className || null,
                        placeholder: inp.placeholder || null
                    })).slice(0, 20),
                    fileInputs: fileInputs.map(inp => ({
                        id: inp.id || null,
                        className: inp.className || null,
                        accept: inp.accept || null
                    }))
                };
            }
        """)
        
        log_operation("page_structure", page_structure)
        logger.info(f"检测到 {len(page_structure['buttons'])} 个按钮")
        logger.info(f"检测到 {len(page_structure['inputs'])} 个输入框")
        logger.info(f"检测到 {len(page_structure['fileInputs'])} 个文件上传输入框")
        
        logger.info("=" * 60)
        logger.info("页面已加载完成！")
        logger.info("现在可以在浏览器中操作，所有操作将被记录")
        logger.info(f"操作日志保存在: {LOG_FILE}")
        logger.info("=" * 60)
        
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
                    break
        except KeyboardInterrupt:
            logger.info("收到退出信号，正在保存日志...")
            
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


if __name__ == "__main__":
    asyncio.run(main())

