"""
utils.py - 通用工具函数模块

提供项目中共用的辅助功能，如环境变量加载、时间格式化等。
"""

import os
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv


def load_env() -> dict:
    """
    加载环境变量配置。
    
    优先加载项目根目录下的 .env 文件，如果不存在则使用 .env.example。
    
    Returns:
        dict: 包含所有配置项的字典
    """
    # 获取项目根目录
    project_root = Path(__file__).parent
    env_file = project_root / ".env"
    env_example = project_root / ".env.example"
    
    # 优先加载 .env，否则加载 .env.example
    if env_file.exists():
        load_dotenv(env_file)
    elif env_example.exists():
        load_dotenv(env_example)
    
    # 返回配置字典
    config = {
        # 阿里云百炼 (通义千问) - 优先使用
        "dashscope_api_key": os.getenv("DASHSCOPE_API_KEY", ""),
        "dashscope_base_url": os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        "dashscope_model": os.getenv("DASHSCOPE_MODEL", "qwen-max"),
        # OpenAI
        "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
        "openai_base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        # DeepSeek
        "deepseek_api_key": os.getenv("DEEPSEEK_API_KEY", ""),
        "deepseek_base_url": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
        # 通用配置
        "use_mock_llm": os.getenv("USE_MOCK_LLM", "true").lower() == "true",
        "refresh_interval": int(os.getenv("REFRESH_INTERVAL", "60")),
    }
    
    return config


def get_current_time_str(fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    获取当前时间的格式化字符串。
    
    Args:
        fmt: 时间格式字符串，默认为 "YYYY-MM-DD HH:MM:SS"
    
    Returns:
        str: 格式化后的时间字符串
    """
    return datetime.now().strftime(fmt)


def format_price(price: float, currency: str = "¥") -> str:
    """
    格式化价格显示。
    
    Args:
        price: 价格数值
        currency: 货币符号，默认为人民币 ¥
    
    Returns:
        str: 格式化后的价格字符串，如 "¥523.45"
    """
    return f"{currency}{price:,.2f}"


def calculate_change_percent(current: float, previous: float) -> float:
    """
    计算涨跌幅百分比。
    
    Args:
        current: 当前价格
        previous: 前一价格
    
    Returns:
        float: 涨跌幅百分比（如 2.5 表示上涨 2.5%）
    """
    if previous == 0:
        return 0.0
    return ((current - previous) / previous) * 100


def get_change_emoji(change_percent: float) -> str:
    """
    根据涨跌幅返回对应的 emoji。
    
    Args:
        change_percent: 涨跌幅百分比
    
    Returns:
        str: 表示涨跌的 emoji
    """
    if change_percent > 1:
        return "🚀"  # 大涨
    elif change_percent > 0:
        return "📈"  # 小涨
    elif change_percent < -1:
        return "💥"  # 大跌
    elif change_percent < 0:
        return "📉"  # 小跌
    else:
        return "➡️"  # 持平


# ============ 模块测试 ============
if __name__ == "__main__":
    print("=== utils.py 模块测试 ===")
    
    # 测试环境变量加载
    config = load_env()
    print(f"配置加载成功: USE_MOCK_LLM = {config['use_mock_llm']}")
    
    # 测试时间格式化
    print(f"当前时间: {get_current_time_str()}")
    
    # 测试价格格式化
    print(f"价格格式化: {format_price(523.45)}")
    
    # 测试涨跌幅计算
    change = calculate_change_percent(525.0, 520.0)
    print(f"涨跌幅: {change:.2f}% {get_change_emoji(change)}")
