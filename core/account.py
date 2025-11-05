"""账号核心业务逻辑 - 单个账号管理器"""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from camoufox import AsyncCamoufox

from core.models import AccountConfig, AccountStatus
from utils.page_utils import CHECK_CREDITS_SCRIPT, CHECK_LOGIN_STATUS_SCRIPT

logger = logging.getLogger(__name__)

# Minimax 文本转语音页面 URL
MINIMAX_TTS_URL = "https://www.minimax.io/audio/text-to-speech"


class Account:
    """单个账号管理器"""
    
    def __init__(self, config: AccountConfig, headless: bool = True):
        self.config = config
        self.headless = headless
        self.browser_context: Optional[AsyncCamoufox] = None
        self.browser = None
        self.page = None
        self._initialized = False
        self._initialized_page = False
        self._lock = asyncio.Lock()
        self._status = AccountStatus(
            account_id=config.account_id,
            name=config.name,
            credits=None,
            last_checked=None,
            is_available=True,
            error_message=None
        )
    
    async def initialize(self):
        """初始化账号的浏览器上下文"""
        if self._initialized:
            return
        
        async with self._lock:
            if self._initialized:
                return
            
            # 检查并清理残留的锁文件
            await self._check_and_cleanup_browser()
            
            # 确保用户数据目录存在
            self.config.user_data_dir.mkdir(parents=True, exist_ok=True)
            
            # 创建浏览器实例
            # Media & Audio 指纹伪装配置
            # 参考: https://camoufox.com/fingerprint/media-audio/
            fingerprint_config = {
                "mediaDevices:enabled": True,  # 启用媒体设备伪装
                "mediaDevices:micros": 3,      # 麦克风数量（默认3）
                "mediaDevices:webcams": 1,      # 摄像头数量（默认1）
                "mediaDevices:speakers": 1,    # 扬声器数量（默认1）
                # AudioContext 配置（可选，使用默认值）
                # "AudioContext:sampleRate": 44100,       # 采样率（可选）
                # "AudioContext:outputLatency": 0.1,      # 输出延迟（可选）
                # "AudioContext:maxChannelCount": 2,      # 最大通道数（可选）
            }
            
            self.browser_context = AsyncCamoufox(
                headless=self.headless,
                persistent_context=True,
                user_data_dir=str(self.config.user_data_dir.absolute()),
                os="macos",
                humanize=True,
                locale="zh-CN,en-US",
                window=(1024, 768),
                disable_coop=True,
                i_know_what_im_doing=True,
                enable_cache=True,
                config=fingerprint_config,  # 传递指纹伪装配置
            )
            
            self.browser = await self.browser_context.__aenter__()
            self._initialized = True
            logger.info(f"账号 {self.config.account_id} 的浏览器已初始化")
    
    async def _check_and_cleanup_browser(self):
        """检查并清理残留的浏览器进程"""
        lock_file = self.config.user_data_dir / "parent.lock"
        if lock_file.exists():
            try:
                lock_file.unlink()
                logger.debug(f"账号 {self.config.account_id}: 已清理残留的浏览器锁文件")
            except Exception as e:
                logger.warning(f"账号 {self.config.account_id}: 清理锁文件时出错: {e}")
    
    async def get_page(self):
        """获取或创建页面实例"""
        # 如果账号未启用，不初始化浏览器
        if not self.config.enabled:
            raise Exception(f"账号 {self.config.account_id} 未启用，无法获取页面")
        
        if not self._initialized:
            await self.initialize()
        
        if self.page is None or self.page.is_closed():
            if self.browser is None:
                await self.initialize()
            
            self.page = await self.browser.new_page()
            await self.page.set_viewport_size({"width": 1024, "height": 768})
            
            # 导航到目标页面
            if not self._initialized_page:
                await self.page.goto(MINIMAX_TTS_URL, wait_until="networkidle", timeout=60000)
                # 等待 Cloudflare 验证完成（如果触发）
                from utils.cloudflare import check_and_wait_cloudflare
                await check_and_wait_cloudflare(self.page, timeout=60)
                self._initialized_page = True
        
        return self.page
    
    async def check_credits(self) -> Optional[int]:
        """
        检查账号剩余点数
        
        Returns:
            剩余点数，如果获取失败返回 None
        """
        # 如果账号未启用，返回 None
        if not self.config.enabled:
            logger.debug(f"账号 {self.config.account_id} 未启用，跳过点数检查")
            return None
        
        try:
            page = await self.get_page()
            
            # 等待页面加载完成
            await page.wait_for_load_state("networkidle")
            await asyncio.sleep(1)
            
            # 获取剩余点数（使用工具脚本）
            credits_text = await page.evaluate(CHECK_CREDITS_SCRIPT)
            
            if credits_text:
                credits = int(credits_text.replace(',', '').replace(' ', ''))
                
                # 更新状态
                self._status.credits = credits
                self._status.last_checked = datetime.now()
                self._status.is_available = True
                self._status.error_message = None
                
                logger.info(f"账号 {self.config.account_id} ({self.config.name}) 剩余点数: {credits:,}")
                return credits
            
            # 如果获取不到点数，可能是未登录
            self._status.is_available = False
            self._status.error_message = "无法获取点数，可能未登录"
            logger.warning(f"账号 {self.config.account_id} ({self.config.name}): 无法获取点数，可能未登录")
            return None
            
        except Exception as e:
            self._status.is_available = False
            self._status.error_message = str(e)
            logger.error(f"账号 {self.config.account_id} ({self.config.name}) 检查点数时出错: {e}", exc_info=True)
            return None
    
    async def check_login_status(self) -> bool:
        """检查是否已登录"""
        try:
            page = await self.get_page()
            await page.wait_for_load_state("networkidle")
            
            # 使用工具脚本检查登录状态
            login_status = await page.evaluate(CHECK_LOGIN_STATUS_SCRIPT)
            
            is_logged_in = login_status.get("is_logged_in", False)
            self._status.is_available = is_logged_in
            return is_logged_in
            
        except Exception as e:
            logger.error(f"账号 {self.config.account_id} 检查登录状态时出错: {e}")
            self._status.is_available = False
            return False
    
    def get_status(self) -> AccountStatus:
        """获取账号状态"""
        return self._status
    
    async def close(self):
        """关闭账号的浏览器上下文"""
        if self.browser_context:
            try:
                await self.browser_context.__aexit__(None, None, None)
                logger.info(f"账号 {self.config.account_id} 的浏览器已关闭")
            except Exception as e:
                logger.warning(f"账号 {self.config.account_id} 关闭浏览器时出错: {e}")
            finally:
                self.browser_context = None
                self.browser = None
                self.page = None
                self._initialized = False
                self._initialized_page = False

