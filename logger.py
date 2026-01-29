"""
logger.py - 统一日志系统

功能：
1. 统一的日志格式
2. 控制台 + 文件双输出
3. 日志文件按天轮转，保留 7 天
4. 错误日志单独记录
"""

import os
import sys
import logging
from logging.handlers import TimedRotatingFileHandler
from datetime import datetime
from pathlib import Path

from utils import load_env


# 日志目录
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

# 日志格式
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# 颜色代码 (控制台)
COLORS = {
    "DEBUG": "\033[36m",     # 青色
    "INFO": "\033[32m",      # 绿色
    "WARNING": "\033[33m",   # 黄色
    "ERROR": "\033[31m",     # 红色
    "CRITICAL": "\033[35m",  # 紫色
    "RESET": "\033[0m",      # 重置
}


class ColoredFormatter(logging.Formatter):
    """带颜色的控制台日志格式化器。"""
    
    def format(self, record):
        # 添加颜色
        color = COLORS.get(record.levelname, COLORS["RESET"])
        record.levelname = f"{color}{record.levelname}{COLORS['RESET']}"
        return super().format(record)


def setup_logger(
    name: str = "goldwatcher",
    level: str = None,
) -> logging.Logger:
    """
    创建并配置日志记录器。
    
    Args:
        name: 日志记录器名称
        level: 日志级别 (DEBUG/INFO/WARNING/ERROR)
    
    Returns:
        logging.Logger: 配置好的日志记录器
    """
    # 从环境变量读取日志级别
    if level is None:
        config = load_env()
        level = os.getenv("LOG_LEVEL", "INFO").upper()
    
    # 创建日志记录器
    logger = logging.getLogger(name)
    
    # 避免重复添加 handler
    if logger.handlers:
        return logger
    
    logger.setLevel(getattr(logging, level, logging.INFO))
    
    # ========== 控制台 Handler ==========
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(ColoredFormatter(LOG_FORMAT, DATE_FORMAT))
    logger.addHandler(console_handler)
    
    # ========== 文件 Handler (全部日志) ==========
    app_log_file = LOG_DIR / "app.log"
    file_handler = TimedRotatingFileHandler(
        app_log_file,
        when="midnight",      # 每天午夜轮转
        interval=1,
        backupCount=7,        # 保留 7 天
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
    file_handler.suffix = "%Y-%m-%d"  # 备份文件后缀
    logger.addHandler(file_handler)
    
    # ========== 错误日志 Handler ==========
    error_log_file = LOG_DIR / "error.log"
    error_handler = TimedRotatingFileHandler(
        error_log_file,
        when="midnight",
        interval=1,
        backupCount=30,       # 错误日志保留 30 天
        encoding="utf-8",
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
    error_handler.suffix = "%Y-%m-%d"
    logger.addHandler(error_handler)
    
    return logger


def get_logger(name: str = None) -> logging.Logger:
    """
    获取日志记录器（简化接口）。
    
    Args:
        name: 模块名称，如 "data_loader"、"news_agent"
    
    Returns:
        logging.Logger: 日志记录器
    """
    if name:
        full_name = f"goldwatcher.{name}"
    else:
        full_name = "goldwatcher"
    
    # 确保根日志器已初始化
    setup_logger("goldwatcher")
    
    return logging.getLogger(full_name)


def log_exception(logger: logging.Logger, e: Exception, context: str = ""):
    """
    记录异常详情。
    
    Args:
        logger: 日志记录器
        e: 异常对象
        context: 上下文描述
    """
    import traceback
    
    error_msg = f"{context}\n异常类型: {type(e).__name__}\n异常信息: {str(e)}\n"
    error_msg += f"堆栈追踪:\n{traceback.format_exc()}"
    
    logger.error(error_msg)


# ============ 模块测试 ============
if __name__ == "__main__":
    # 初始化日志
    logger = get_logger("test")
    
    print(f"日志目录: {LOG_DIR}")
    print("-" * 50)
    
    # 测试各级别日志
    logger.debug("这是一条 DEBUG 日志")
    logger.info("这是一条 INFO 日志")
    logger.warning("这是一条 WARNING 日志")
    logger.error("这是一条 ERROR 日志")
    
    # 测试异常记录
    try:
        result = 1 / 0
    except Exception as e:
        log_exception(logger, e, "测试除零异常")
    
    print("-" * 50)
    print(f"日志已写入: {LOG_DIR / 'app.log'}")
    print(f"错误日志: {LOG_DIR / 'error.log'}")
