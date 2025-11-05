"""日志配置工具"""

import logging


def setup_logging(level: int = logging.INFO):
    """
    配置日志格式
    
    Args:
        level: 日志级别，默认为 INFO
    """
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )


def get_logger(name: str) -> logging.Logger:
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称（通常是 __name__）
    
    Returns:
        日志记录器实例
    """
    return logging.getLogger(name)

