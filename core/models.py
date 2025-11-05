"""数据模型定义"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from pydantic import BaseModel


# ==================== 账号配置和状态模型 ====================

@dataclass
class AccountConfig:
    """账号配置"""
    account_id: str  # 账号标识（唯一）
    name: str  # 账号名称（可选，用于显示）
    user_data_dir: Path  # 用户数据目录（持久化上下文）
    enabled: bool = True  # 是否启用
    priority: int = 0  # 优先级（数字越大优先级越高）


@dataclass
class AccountStatus:
    """账号状态信息"""
    account_id: str
    name: str
    credits: Optional[int] = None  # 剩余点数
    last_checked: Optional[datetime] = None  # 最后检查时间
    is_available: bool = True  # 是否可用（是否已登录）
    error_message: Optional[str] = None  # 错误信息


# ==================== API 请求模型 ====================

class SpeechRequest(BaseModel):
    """OpenAI TTS API 请求模型"""
    model: str = "tts-1"  # 模型名称（兼容 OpenAI 格式，实际使用 Minimax 的模型名称，如 "abab5.5-chat"、"abab6.5s" 等；如果使用默认值或为空，则使用当前页面选择的模型）
    input: str  # 要转换的文本
    voice: str = "alloy"  # 音色名称（兼容 OpenAI 格式，但实际使用 Minimax 的自定义音色名称，如 "王丽冉"、"test" 等；如果使用默认值或为空，则使用当前页面选择的音色）
    response_format: str = "mp3"  # 音频格式
    speed: float = 1.0  # 语速（可选）
    account_id: Optional[str] = None  # 可选：指定使用的账号ID（如果不指定则自动选择）


class AddAccountRequest(BaseModel):
    """添加账号请求"""
    account_id: str
    name: str
    user_data_dir: str
    enabled: bool = True
    priority: int = 0


class UpdateAccountRequest(BaseModel):
    """更新账号请求"""
    enabled: Optional[bool] = None
    priority: Optional[int] = None


# ==================== 音色管理请求模型 ====================

class AddVoiceRequest(BaseModel):
    """添加音色请求"""
    audio_file_path: str  # 音频文件路径（本地文件路径）
    language: str  # 语言（如 "Chinese (Mandarin)", "English"）
    test_text: Optional[str] = None  # 测试文本（可选，用于生成预览）
    voice_name: str  # 音色名称
    gender: str  # 性别（"Male" 或 "Female"）
    description: Optional[str] = None  # 描述（可选）
    account_id: Optional[str] = None  # 可选：指定使用的账号ID（如果不指定则自动选择）


class SyncVoiceRequest(BaseModel):
    """音色同步请求模型"""
    voice_name: str  # 要同步的音色名称
    account_id: Optional[str] = None  # 可选：指定同步到的账号ID（如果不指定则同步到所有启用的账号）

