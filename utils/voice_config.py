"""音色配置管理工具 - 管理音色的本地配置"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# 音色配置文件路径
VOICES_CONFIG_PATH = Path("voices_config.json")


class VoiceConfig:
    """音色配置数据模型"""
    def __init__(
        self,
        voice_name: str,
        language: str,
        gender: str,
        description: Optional[str] = None,
        audio_file_path: Optional[str] = None,
        created_at: Optional[str] = None,
        account_ids: Optional[List[str]] = None
    ):
        self.voice_name = voice_name
        self.language = language
        self.gender = gender
        self.description = description
        self.audio_file_path = audio_file_path
        self.created_at = created_at
        self.account_ids = account_ids or []  # 已同步到的账号ID列表
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "voice_name": self.voice_name,
            "language": self.language,
            "gender": self.gender,
            "description": self.description,
            "audio_file_path": self.audio_file_path,
            "created_at": self.created_at,
            "account_ids": self.account_ids
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "VoiceConfig":
        """从字典创建"""
        return cls(
            voice_name=data.get("voice_name"),
            language=data.get("language"),
            gender=data.get("gender"),
            description=data.get("description"),
            audio_file_path=data.get("audio_file_path"),
            created_at=data.get("created_at"),
            account_ids=data.get("account_ids", [])
        )


def load_voices_config(config_path: Optional[Path] = None) -> Dict[str, VoiceConfig]:
    """
    从配置文件加载音色配置
    
    Returns:
        音色名称到配置的字典
    """
    if config_path is None:
        config_path = VOICES_CONFIG_PATH
    
    if not config_path.exists():
        logger.debug(f"音色配置文件不存在: {config_path}，返回空配置")
        return {}
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        voices = {}
        for voice_data in data.get("voices", []):
            voice = VoiceConfig.from_dict(voice_data)
            voices[voice.voice_name] = voice
        
        logger.info(f"已加载 {len(voices)} 个音色配置")
        return voices
    except Exception as e:
        logger.error(f"加载音色配置时出错: {e}", exc_info=True)
        return {}


def save_voices_config(voices: Dict[str, VoiceConfig], config_path: Optional[Path] = None):
    """
    保存音色配置到文件
    
    Args:
        voices: 音色名称到配置的字典
        config_path: 配置文件路径（可选）
    """
    if config_path is None:
        config_path = VOICES_CONFIG_PATH
    
    try:
        # 确保目录存在
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 转换为字典列表
        voices_data = {
            "voices": [voice.to_dict() for voice in voices.values()]
        }
        
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(voices_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"已保存 {len(voices)} 个音色配置到: {config_path}")
    except Exception as e:
        logger.error(f"保存音色配置时出错: {e}", exc_info=True)
        raise


def add_voice_to_config(
    voice_name: str,
    language: str,
    gender: str,
    description: Optional[str] = None,
    audio_file_path: Optional[str] = None,
    account_id: Optional[str] = None,
    config_path: Optional[Path] = None
) -> VoiceConfig:
    """
    添加音色到配置
    
    Args:
        voice_name: 音色名称
        language: 语言
        gender: 性别
        description: 描述
        audio_file_path: 音频文件路径
        account_id: 已同步到的账号ID
        config_path: 配置文件路径（可选）
    
    Returns:
        创建的音色配置对象
    """
    from datetime import datetime
    
    voices = load_voices_config(config_path)
    
    if voice_name in voices:
        # 如果音色已存在，更新账号列表
        voice = voices[voice_name]
        if account_id and account_id not in voice.account_ids:
            voice.account_ids.append(account_id)
        logger.info(f"音色 {voice_name} 已存在，已更新账号列表")
    else:
        # 创建新音色配置
        voice = VoiceConfig(
            voice_name=voice_name,
            language=language,
            gender=gender,
            description=description,
            audio_file_path=audio_file_path,
            created_at=datetime.now().isoformat(),
            account_ids=[account_id] if account_id else []
        )
        voices[voice_name] = voice
        logger.info(f"添加新音色配置: {voice_name}")
    
    save_voices_config(voices, config_path)
    return voice


def get_voice_from_config(voice_name: str, config_path: Optional[Path] = None) -> Optional[VoiceConfig]:
    """
    从配置获取音色
    
    Args:
        voice_name: 音色名称
        config_path: 配置文件路径（可选）
    
    Returns:
        音色配置对象，如果不存在返回 None
    """
    voices = load_voices_config(config_path)
    return voices.get(voice_name)


def get_all_voices_from_config(config_path: Optional[Path] = None) -> List[VoiceConfig]:
    """
    获取所有音色配置
    
    Args:
        config_path: 配置文件路径（可选）
    
    Returns:
        所有音色配置的列表
    """
    voices = load_voices_config(config_path)
    return list(voices.values())

