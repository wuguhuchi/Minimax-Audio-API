"""文件操作工具函数"""

import hashlib
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# 音频保存目录
AUDIO_OUTPUT_DIR = Path("audio_output")
AUDIO_OUTPUT_DIR.mkdir(exist_ok=True)


def generate_unique_filename(text: str, extension: str = "mp3") -> str:
    """
    生成唯一的文件名
    
    Args:
        text: 文本内容（用于生成有意义的文件名）
        extension: 文件扩展名
    
    Returns:
        唯一的文件名
    """
    # 生成时间戳
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 生成UUID的一部分（确保唯一性）
    unique_id = str(uuid.uuid4())[:8]
    
    # 从文本生成哈希值（用于文件名，但确保唯一性）
    text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()[:8]
    
    # 清理文本，生成可读的文件名部分（限制长度）
    safe_text = "".join(c for c in text[:30] if c.isalnum() or c in (' ', '-', '_', '.')).strip()
    safe_text = safe_text.replace(' ', '_')
    if not safe_text:
        safe_text = "audio"
    
    # 组合文件名：时间戳_文本_哈希_UUID.扩展名
    filename = f"{timestamp}_{safe_text}_{text_hash}_{unique_id}.{extension}"
    
    return filename


async def save_audio_to_file(audio_data: bytes, text: str) -> Optional[Path]:
    """
    保存音频文件到本地
    
    Args:
        audio_data: 音频文件的字节数据
        text: 文本内容（用于生成文件名）
    
    Returns:
        保存的文件路径，如果失败返回 None
    """
    try:
        # 生成唯一文件名
        filename = generate_unique_filename(text, "mp3")
        output_path = AUDIO_OUTPUT_DIR / filename
        
        # 确保目录存在
        output_path.parent.mkdir(exist_ok=True, parents=True)
        
        # 保存文件
        with open(output_path, "wb") as f:
            f.write(audio_data)
        
        logger.info(f"音频已保存到本地: {output_path}")
        return output_path
        
    except Exception as e:
        logger.error(f"保存音频文件时出错: {e}")
        return None

