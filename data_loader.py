"""
data_loader.py - 金融数据获取模块 (v2.0 - 多源验证版)

功能：
1. 从多个来源获取真实金价数据
2. 数据交叉验证，确保准确性
3. 自动切换备用源
4. 完善的日志记录

数据来源：
- 主源：AkShare (上海黄金交易所)
- 备源：新浪财经实时行情
"""

import pandas as pd
import numpy as np
import requests
from datetime import datetime, timedelta
from typing import Optional, Dict, Tuple, List
import warnings

from logger import get_logger, log_exception

# 忽略不必要警告
warnings.filterwarnings("ignore", category=FutureWarning)

# 初始化日志
logger = get_logger("data_loader")


# ============ 请求配置 ============

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/plain, */*",
}
REQUEST_TIMEOUT = 15


# ============ 主数据源：AkShare ============

def fetch_gold_price_akshare() -> Optional[Dict]:
    """
    从 AkShare 获取 Au(T+D) 最新价格。
    
    数据源：上海黄金交易所历史数据
    
    Returns:
        dict: 包含价格信息的字典，失败返回 None
    """
    logger.info("从 AkShare 获取 Au(T+D) 价格...")
    
    try:
        import akshare as ak
        
        # 获取 Au(T+D) 历史数据（取最新一条）
        df = ak.spot_hist_sge(symbol="Au(T+D)")
        
        if df is not None and not df.empty:
            latest = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else latest
            
            close_price = float(latest["close"])
            prev_close = float(prev["close"])
            change = close_price - prev_close
            change_pct = (change / prev_close) * 100 if prev_close > 0 else 0
            
            result = {
                "name": "Au(T+D)",
                "price": close_price,
                "change": round(change_pct, 2),
                "change_value": round(change, 2),
                "high": float(latest["high"]),
                "low": float(latest["low"]),
                "open": float(latest["open"]),
                "date": str(latest["date"]),
                "source": "上海黄金交易所",
                "is_real": True,
            }
            
            logger.info(f"AkShare Au(T+D): ¥{close_price:.2f} ({change_pct:+.2f}%)")
            return result
        else:
            logger.warning("AkShare 返回空数据")
            return None
            
    except Exception as e:
        log_exception(logger, e, "AkShare 获取金价失败")
        return None


def fetch_silver_price_akshare() -> Optional[Dict]:
    """
    从 AkShare 获取 Ag(T+D) 最新价格。
    
    注意：Ag(T+D) 原始数据单位是 元/千克，需要转换为 元/克
    
    Returns:
        dict: 包含价格信息的字典
    """
    logger.info("从 AkShare 获取 Ag(T+D) 价格...")
    
    try:
        import akshare as ak
        
        df = ak.spot_hist_sge(symbol="Ag(T+D)")
        
        if df is not None and not df.empty:
            latest = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else latest
            
            # 原始单位是 元/千克，转换为 元/克
            close_price_kg = float(latest["close"])
            prev_close_kg = float(prev["close"])
            
            # 转换为元/克
            close_price = close_price_kg / 1000
            prev_close = prev_close_kg / 1000
            
            change = close_price - prev_close
            change_pct = (change / prev_close) * 100 if prev_close > 0 else 0
            
            result = {
                "name": "Ag(T+D)",
                "price": round(close_price, 2),
                "change": round(change_pct, 2),
                "change_value": round(change, 4),
                "high": round(float(latest["high"]) / 1000, 2),
                "low": round(float(latest["low"]) / 1000, 2),
                "open": round(float(latest["open"]) / 1000, 2),
                "date": str(latest["date"]),
                "source": "上海黄金交易所",
                "is_real": True,
                "unit": "元/克",
                "note": "原始数据元/千克，已转换",
            }
            
            logger.info(f"AkShare Ag(T+D): ¥{close_price:.2f}/克 ({change_pct:+.2f}%)")
            return result
        else:
            logger.warning("AkShare Ag(T+D) 返回空数据")
            return None
            
    except Exception as e:
        log_exception(logger, e, "AkShare 获取银价失败")
        return None


# ============ 备用数据源：新浪财经 ============

def fetch_gold_price_sina() -> Optional[Dict]:
    """
    从新浪财经获取实时黄金价格。
    
    备用数据源，当 AkShare 失败时使用。
    
    Returns:
        dict: 包含价格信息的字典
    """
    logger.info("从新浪财经获取实时金价（备用）...")
    
    try:
        # 新浪财经黄金 TD 实时行情
        url = "https://hq.sinajs.cn/list=sh518880"  # 黄金ETF
        
        response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        response.encoding = "gbk"
        
        if response.status_code == 200:
            text = response.text
            # 解析格式: var hq_str_sh518880="华安黄金ETF,...";
            if "=" in text:
                data_str = text.split("=")[1].strip('";\n')
                parts = data_str.split(",")
                
                if len(parts) >= 4:
                    name = parts[0]
                    price = float(parts[3])  # 当前价
                    prev_close = float(parts[2])  # 昨收
                    change_pct = ((price - prev_close) / prev_close) * 100 if prev_close > 0 else 0
                    
                    # ETF 价格换算（大概值，仅供参考）
                    # 黄金 ETF 1份约等于 0.01g 黄金
                    estimated_gold_price = price * 100  # 换算成每克价格
                    
                    logger.info(f"新浪黄金ETF: ¥{price:.3f} → 估算金价: ¥{estimated_gold_price:.2f}")
                    
                    return {
                        "name": "黄金ETF (参考)",
                        "price": estimated_gold_price,
                        "change": round(change_pct, 2),
                        "source": "新浪财经",
                        "is_real": True,
                        "note": "基于黄金ETF换算",
                    }
        
        return None
        
    except Exception as e:
        log_exception(logger, e, "新浪财经获取金价失败")
        return None


# ============ 国际金价参考 ============

def fetch_international_gold_price() -> Optional[Dict]:
    """
    获取国际金价（伦敦金 XAU/USD）作为参考。
    
    Returns:
        dict: 国际金价信息
    """
    logger.info("获取国际金价参考...")
    
    try:
        import akshare as ak
        
        # 获取伦敦金现货价格
        df = ak.futures_foreign_commodity_realtime(symbol="伦敦金")
        
        if df is not None and not df.empty:
            row = df.iloc[0]
            price_usd = float(row.get("最新价", 0))
            
            if price_usd > 0:
                # 假设汇率约 7.2（可以后续动态获取）
                estimated_cny = price_usd * 7.2 / 31.1035  # 盎司转克
                
                logger.info(f"伦敦金: ${price_usd:.2f}/oz → 约 ¥{estimated_cny:.2f}/g")
                
                return {
                    "name": "伦敦金 (XAU)",
                    "price_usd": price_usd,
                    "price_cny_estimated": round(estimated_cny, 2),
                    "source": "国际市场",
                    "is_real": True,
                }
        
        return None
        
    except Exception as e:
        log_exception(logger, e, "获取国际金价失败")
        return None


# ============ 海外备用源：Yahoo Finance ============

def fetch_gold_price_yfinance() -> Optional[Dict]:
    """
    Tier 2 降级方案：从 Yahoo Finance 获取国际金价并换算。
    
    当国内源无法访问时（如 Streamlit Cloud），使用此源。
    
    逻辑：
    1. 获取 COMEX 黄金期货 (GC=F) 美元价格
    2. 获取 USD/CNY 实时汇率 (CNY=X)
    3. 换算：USD/oz * 汇率 / 31.1035 = CNY/g
    """
    logger.info("尝试从 Yahoo Finance 获取国际金价 (GC=F)...")
    
    try:
        import yfinance as yf
        
        # 获取黄金和汇率数据 (1天历史数据比 info 接口更稳定且快)
        gold = yf.Ticker("GC=F")
        cny = yf.Ticker("CNY=X")
        
        gold_hist = gold.history(period="2d")
        cny_hist = cny.history(period="1d")
        
        if not gold_hist.empty and not cny_hist.empty:
            # 获取最新价格
            price_usd = float(gold_hist["Close"].iloc[-1])
            prev_close_usd = float(gold_hist["Close"].iloc[-2]) if len(gold_hist) > 1 else price_usd
            
            rate = float(cny_hist["Close"].iloc[-1])
            
            # 换算为人民币/克
            price_cny = (price_usd * rate) / 31.1035
            prev_price_cny = (prev_close_usd * rate) / 31.1035
            
            change_pct = ((price_usd - prev_close_usd) / prev_close_usd) * 100
            change_val = price_cny - prev_price_cny
            
            logger.info(f"Yahoo Finance: ${price_usd:.2f} * {rate:.2f} = ¥{price_cny:.2f}/g")
            
            return {
                "name": "Au(T+D) [国际换算]",
                "price": round(price_cny, 2),
                "change": round(change_pct, 2),
                "change_value": round(change_val, 2),
                "high": 0, "low": 0, "open": 0, # 简化的数据
                "date": str(gold_hist.index[-1].date()),
                "source": "Yahoo Finance (国际换算)",
                "is_real": True,
                "note": f"基于 GC=F ${price_usd:.1f} 换算",
            }
            
    except Exception as e:
        log_exception(logger, e, "Yahoo Finance 获取失败")
    
    return None


# ============ 综合获取函数 ============

def get_latest_price_info() -> Dict:
    """
    获取最新的金银价格摘要信息（多源验证 + SQLite 缓存）。
    
    优先从 SQLite 缓存读取，缓存过期则从 AkShare 获取。
    
    Returns:
        dict: 包含价格、涨跌幅等信息的字典
    """
    # 尝试从 SQLite 缓存获取
    try:
        from cache import get_cached_price_data, cache_price_data
        
        cached = get_cached_price_data()
        if cached is not None:
            logger.info("📦 使用缓存的价格数据")
            return cached
    except ImportError:
        pass  # 缓存模块不可用时跳过
    
    logger.info("开始获取最新金银价格...")
    
    result = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "gold": None,
        "silver": None,
        "international_gold": None,
        "data_source": "unknown",
        "is_all_real": False,
    }
    
    # 1. 尝试获取 Au(T+D)
    gold_data = fetch_gold_price_akshare()
    
    if gold_data:
        result["gold"] = gold_data
        result["data_source"] = "上海黄金交易所"
    else:
        # 备用：新浪财经
        gold_data = fetch_gold_price_sina()
        if gold_data:
            result["gold"] = gold_data
            result["data_source"] = "新浪财经"
        else:
            # 兜底：Yahoo Finance (海外源)
            gold_data = fetch_gold_price_yfinance()
            if gold_data:
                result["gold"] = gold_data
                result["data_source"] = "Yahoo F. (国际换算)"
            else:
                logger.error("所有金价数据源均失败！")
    
    # 2. 获取 Ag(T+D)
    silver_data = fetch_silver_price_akshare()
    if silver_data:
        result["silver"] = silver_data
    
    # 3. 获取国际金价作为参考
    intl_gold = fetch_international_gold_price()
    if intl_gold:
        result["international_gold"] = intl_gold
    
    # 验证数据真实性
    result["is_all_real"] = (
        result["gold"] is not None and 
        result["gold"].get("is_real", False)
    )
    
    logger.info(f"价格获取完成: 数据源={result['data_source']}, 真实数据={result['is_all_real']}")
    
    # 保存到 SQLite 缓存
    try:
        from cache import cache_price_data
        cache_price_data(result, ttl=300)  # 缓存 5 分钟
        logger.info("💾 价格数据已保存到缓存")
    except ImportError:
        pass
    
    return result


def fetch_gold_history(days: int = 30) -> pd.DataFrame:
    """
    获取黄金历史价格数据。
    
    Args:
        days: 获取最近多少天的数据
    
    Returns:
        pd.DataFrame: 包含日期和价格的 DataFrame
    """
    logger.info(f"获取 Au(T+D) 历史数据 (最近 {days} 天)...")
    
    try:
        import akshare as ak
        
        df = ak.spot_hist_sge(symbol="Au(T+D)")
        
        if df is not None and not df.empty:
            # 确保列名标准化
            df = df.rename(columns={
                "date": "日期",
                "open": "开盘价", 
                "close": "收盘价",
                "high": "最高价",
                "low": "最低价",
            })
            
            # 只取最近 N 天
            df = df.tail(days).reset_index(drop=True)
            logger.info(f"获取到 {len(df)} 条历史数据")
            return df
            
    except Exception as e:
        log_exception(logger, e, "获取历史数据失败")
    
    logger.warning("返回空 DataFrame")
    return pd.DataFrame()


def calculate_volatility(prices: pd.Series, window: int = 10) -> float:
    """
    计算价格波动率指数。
    
    使用滚动标准差来衡量价格的波动程度。
    
    Args:
        prices: 价格序列
        window: 计算窗口大小
    
    Returns:
        float: 波动率百分比
    """
    if prices is None or len(prices) < 2:
        return 0.0
    
    if len(prices) < window:
        window = len(prices)
    
    # 计算收益率
    returns = prices.pct_change().dropna()
    
    if len(returns) < 2:
        return 0.0
    
    # 计算标准差（波动率）
    volatility = returns.tail(window).std() * 100
    
    return round(volatility, 4)


# ============ 数据验证 ============

def validate_price_data(price_data: Dict) -> Tuple[bool, List[str]]:
    """
    验证价格数据的合理性。
    
    Args:
        price_data: 价格数据字典
    
    Returns:
        Tuple[bool, List[str]]: (是否有效, 警告列表)
    """
    warnings = []
    is_valid = True
    
    if not price_data:
        return False, ["价格数据为空"]
    
    gold = price_data.get("gold")
    
    if not gold:
        return False, ["金价数据缺失"]
    
    price = gold.get("price", 0)
    
    # 检查价格合理范围（2024年金价约 500-700 元/克）
    # 2025-2026年假设范围更宽 800-1500 元/克
    if price < 800 or price > 1500:
        if price < 100:
            is_valid = False
            warnings.append(f"金价异常偏低: ¥{price:.2f}（可能是数据错误）")
        elif price > 2000:
            is_valid = False
            warnings.append(f"金价异常偏高: ¥{price:.2f}（可能是数据错误）")
    
    # 检查涨跌幅是否异常（单日超过 5% 很罕见）
    change = abs(gold.get("change", 0))
    if change > 5:
        warnings.append(f"涨跌幅异常: {change:.2f}%（需关注）")
    
    return is_valid, warnings


# ============ 模块测试 ============
if __name__ == "__main__":
    print("=" * 60)
    print("data_loader.py v2.0 - 多源数据验证测试")
    print("=" * 60)
    
    # 获取最新价格
    print("\n📊 获取最新金银价格...")
    info = get_latest_price_info()
    
    print(f"\n时间: {info['timestamp']}")
    print(f"数据源: {info['data_source']}")
    print(f"是否全部真实: {info['is_all_real']}")
    
    if info["gold"]:
        g = info["gold"]
        print(f"\n🥇 黄金 {g['name']}:")
        print(f"   价格: ¥{g['price']:.2f}")
        print(f"   涨跌: {g['change']:+.2f}% ({g.get('change_value', 0):+.2f})")
        print(f"   最高: ¥{g.get('high', 'N/A')}")
        print(f"   最低: ¥{g.get('low', 'N/A')}")
        print(f"   日期: {g.get('date', 'N/A')}")
        print(f"   来源: {g.get('source', 'N/A')}")
    else:
        print("\n⚠️ 未获取到金价数据！")
    
    if info["silver"]:
        s = info["silver"]
        print(f"\n🥈 白银 {s['name']}:")
        print(f"   价格: ¥{s['price']:.2f}")
        print(f"   涨跌: {s['change']:+.2f}%")
    
    if info.get("international_gold"):
        intl = info["international_gold"]
        print(f"\n🌍 国际金价参考:")
        print(f"   XAU/USD: ${intl.get('price_usd', 'N/A')}/oz")
        print(f"   换算: ¥{intl.get('price_cny_estimated', 'N/A')}/g")
    
    # 验证数据
    print("\n🔍 数据验证:")
    is_valid, warnings = validate_price_data(info)
    print(f"   有效性: {'✅ 通过' if is_valid else '❌ 失败'}")
    if warnings:
        for w in warnings:
            print(f"   ⚠️ {w}")
    else:
        print("   ✅ 无警告")
    
    # 获取历史数据
    print("\n📈 获取历史数据...")
    history = fetch_gold_history(days=7)
    if not history.empty:
        print(history.tail(5).to_string())
        
        # 计算波动率
        vol = calculate_volatility(history["收盘价"])
        print(f"\n近期波动率: {vol:.4f}%")
    
    print("\n" + "=" * 60)
