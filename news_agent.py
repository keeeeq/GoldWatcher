"""
news_agent.py - 新闻与情绪分析模块 (v2.0 - 真实数据版)

功能：
1. 从东方财富、新浪财经获取真实黄金新闻
2. 将新闻分类为不同的叙事类型
3. 计算新闻的情绪影响分数
4. 完善的错误处理和日志记录
"""

import re
import time
import random
import requests
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from functools import lru_cache

from logger import get_logger, log_exception

# 初始化日志
logger = get_logger("news_agent")


class NarrativeType(Enum):
    """
    叙事类型枚举。
    
    用于分类新闻的主题方向，帮助理解市场的"主导叙事"。
    """
    GEOPOLITICS = "🌍 地缘政治"     # 战争、制裁、外交事件
    MONETARY = "🏦 货币政策"        # 美联储、利率、QE
    SUPPLY_CHAIN = "🔗 供应链"      # 矿业、物流、产能
    RETAIL_FOMO = "📈 散户情绪"     # FOMO、抢购、恐慌
    MARKET_MOVES = "📊 市场动态"    # 涨跌、收盘、个股异动


@dataclass
class NewsItem:
    """新闻条目数据类。"""
    title: str
    source: str
    timestamp: datetime
    narrative: NarrativeType
    sentiment_score: int
    url: Optional[str] = None
    summary: Optional[str] = None
    is_real: bool = True


# ============ 请求配置 ============
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://finance.sina.com.cn/",
}
REQUEST_TIMEOUT = 10


def _request_with_retry(url: str, params: dict = None) -> Optional[requests.Response]:
    """带重试机制的 HTTP 请求。"""
    for attempt in range(3):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            if response.status_code == 200:
                return response
        except Exception:
            pass
        time.sleep(0.5)
    return None


# ============ 真实新闻源 ============

def fetch_eastmoney_news(count: int = 20, keywords: List[str] = None) -> List[NewsItem]:
    """
    从东方财富获取新闻（支持多关键词）。
    
    Args:
        count: 每个关键词获取的数量
        keywords: 关键词列表，默认 ["黄金"]
    
    Returns:
        List[NewsItem]: 聚合后的新闻列表
    """
    if keywords is None:
        keywords = ["黄金"]
        
    logger.info(f"正在从东方财富获取新闻 (关键词: {keywords}, 数量/词: {count})...")
    news_items = []
    
    try:
        import akshare as ak
        
        for kw in keywords:
            try:
                # 获取指定关键词的新闻
                df = ak.stock_news_em(symbol=kw)
                
                if df is not None and not df.empty:
                    current_items = []
                    for _, row in df.head(count).iterrows():
                        title = row.get("新闻标题", "").strip()
                        url = row.get("新闻链接", "")
                        date_str = str(row.get("发布时间", ""))
                        
                        try:
                            ts = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
                        except:
                            ts = datetime.now()
                        
                        # 标记来源包含关键词信息
                        source_label = f"东方财富-{kw}"
                        
                        current_items.append(NewsItem(
                            title=title,
                            source=source_label,
                            timestamp=ts,
                            narrative=NarrativeType.MARKET_MOVES,
                            sentiment_score=5,
                            url=url,
                            is_real=True
                        ))
                    logger.info(f"东方财富({kw}): 获取到 {len(current_items)} 条")
                    news_items.extend(current_items)
                else:
                    logger.warning(f"东方财富({kw}): 未获取到数据")
                    
            except Exception as e:
                logger.warning(f"东方财富({kw}) 获取失败: {e}")
                
    except Exception as e:
        log_exception(logger, e, "东方财富新闻获取失败")
        
    return news_items


def fetch_sina_news(count: int = 20) -> List[NewsItem]:
    """从新浪财经获取新闻。"""
    logger.info(f"正在从新浪财经获取新闻 (数量: {count})...")
    news_items = []
    url = "https://feed.mix.sina.com.cn/api/roll/get"
    params = {
        "pageid": "155",
        "lid": "1543",
        "num": count,
        "page": 1,
    }
    
    try:
        response = _request_with_retry(url, params)
        if response:
            data = response.json()
            if data.get("result", {}).get("status", {}).get("code") == 0:
                for item in data["result"]["data"]:
                    title = item.get("title", "").strip()
                    if not title: continue
                    
                    try:
                        ts = datetime.fromtimestamp(int(item.get("ctime", 0)))
                    except:
                        ts = datetime.now()
                    
                    news_items.append(NewsItem(
                        title=title,
                        source="新浪财经",
                        timestamp=ts,
                        narrative=NarrativeType.MARKET_MOVES,
                        sentiment_score=5,
                        url=item.get("url", ""),
                        is_real=True
                    ))
                logger.info(f"新浪财经: 获取到 {len(news_items)} 条")
    except Exception as e:
        log_exception(logger, e, "新浪财经获取失败")
    return news_items


def fetch_cls_news(count: int = 20) -> List[NewsItem]:
    """从财联社获取电报（备用）。"""
    # 暂未启用
    return []


def _is_gold_related(text: str) -> bool:
    """
    判断文本是否与黄金/贵金属相关。
    
    Args:
        text: 文本内容
    
    Returns:
        bool: 是否相关
    """
    keywords = [
        "黄金", "金价", "金条", "黄金期货", "COMEX", "伦敦金",
        "白银", "银价", "贵金属", "避险", "Au", "Ag",
        "美联储", "利率", "通胀", "美元", "央行",
        "地缘", "战争", "中东", "俄乌",
    ]
    
    text_lower = text.lower()
    for kw in keywords:
        if kw.lower() in text_lower:
            return True
    return False


# ============ 聚合获取 ============

def fetch_real_news(count: int = 20) -> List[NewsItem]:
    """聚合获取新闻并使用 LLM 进行批量分类。"""
    logger.info(f"开始聚合获取真实新闻 (目标数量: {count})...")
    
    # 1. 获取原始数据 (多关键词深度挖掘)
    all_news = []
    
    # 扩展关键词：覆盖贵金属、宏观政策、货币、地缘
    keywords = ["黄金", "美联储", "美元", "地缘政治"]
    
    # 每个关键词获取一定数量，保证多样性
    per_keyword_count = max(5, count // 2)
    all_news.extend(fetch_eastmoney_news(per_keyword_count, keywords))
    
    # 备用源
    all_news.extend(fetch_sina_news(count))
    
    # 2. 去重
    unique_news = _deduplicate_news(all_news)
    unique_news.sort(key=lambda x: x.timestamp, reverse=True)
    target_news = unique_news[:count]
    
    if not target_news:
        return []
    
    # 3. 批量 LLM 分类
    try:
        from news_classifier import classify_news_batch, NARRATIVE_MAP
        titles = [n.title for n in target_news]
        results = classify_news_batch(titles)
        
        # 更新分类和情绪
        for news, (cat_key, score) in zip(target_news, results):
            # 将字符串键转为枚举
            try:
                found = False
                for n_enum in NarrativeType:
                    if n_enum.name == cat_key:
                        news.narrative = n_enum
                        found = True
                        break
                if not found:
                    news.narrative = NarrativeType.MARKET_MOVES
            except:
                news.narrative = NarrativeType.MARKET_MOVES
            
            news.sentiment_score = score
            
        logger.info("✅ 已完成 LLM 智能分类")
        
    except Exception as e:
        log_exception(logger, e, "LLM 分类失败，使用默认值")
    
    return target_news


def _deduplicate_news(news_list: List[NewsItem]) -> List[NewsItem]:
    """
    基于标题去重。
    
    Args:
        news_list: 新闻列表
    
    Returns:
        List[NewsItem]: 去重后的列表
    """
    seen_titles = set()
    unique = []
    
    for news in news_list:
        # 简化标题用于比较
        simplified = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9]', '', news.title)
        
        if simplified not in seen_titles:
            seen_titles.add(simplified)
            unique.append(news)
    
    return unique


# ============ 模拟新闻 (备用) ============

def fetch_mock_news(count: int = 10) -> List[NewsItem]:
    """
    获取模拟新闻数据（当真实数据源都失败时使用）。
    
    Args:
        count: 返回的新闻数量
    
    Returns:
        List[NewsItem]: 新闻条目列表
    """
    logger.warning("使用模拟新闻数据")
    
    # 模拟新闻库
    mock_news_templates = [
        {"title": "中东局势再度紧张，避险情绪推动金价上涨", "narrative": NarrativeType.GEOPOLITICS, "sentiment_base": 7},
        {"title": "美联储官员暗示可能降息，美元走弱利好黄金", "narrative": NarrativeType.MONETARY, "sentiment_base": 8},
        {"title": "全球央行持续增持黄金储备，需求强劲", "narrative": NarrativeType.RETAIL_FOMO, "sentiment_base": 8},
        {"title": "通胀数据超预期，投资者寻求黄金保值", "narrative": NarrativeType.MONETARY, "sentiment_base": 7},
        {"title": "俄乌冲突持续，地缘风险支撑金价", "narrative": NarrativeType.GEOPOLITICS, "sentiment_base": 8},
        {"title": "南非金矿罢工影响产量，供应趋紧", "narrative": NarrativeType.SUPPLY_CHAIN, "sentiment_base": 7},
        {"title": "中国春节黄金消费旺季，金饰销售增长", "narrative": NarrativeType.RETAIL_FOMO, "sentiment_base": 6},
        {"title": "美国就业数据强劲，美元反弹打压金价", "narrative": NarrativeType.MONETARY, "sentiment_base": 3},
        {"title": "黄金ETF持仓连续五日增加", "narrative": NarrativeType.RETAIL_FOMO, "sentiment_base": 7},
        {"title": "技术面显示金价接近关键阻力位", "narrative": NarrativeType.RETAIL_FOMO, "sentiment_base": 5},
    ]
    
    selected = random.sample(mock_news_templates, min(count, len(mock_news_templates)))
    sources = ["模拟数据"]
    
    news_items = []
    now = datetime.now()
    
    for i, template in enumerate(selected):
        random_minutes = random.randint(0, 1440)
        timestamp = now - timedelta(minutes=random_minutes)
        sentiment = max(1, min(10, template["sentiment_base"] + random.randint(-1, 1)))
        
        news_items.append(NewsItem(
            title=template["title"],
            source=random.choice(sources),
            timestamp=timestamp,
            narrative=template["narrative"],
            sentiment_score=sentiment,
            is_real=False,  # 标记为模拟
        ))
    
    news_items.sort(key=lambda x: x.timestamp, reverse=True)
    return news_items


# ============ 智能获取 ============

def fetch_news(count: int = 15, prefer_real: bool = True) -> List[NewsItem]:
    """
    智能获取新闻：优先真实数据，失败则回退模拟。
    
    Args:
        count: 期望获取的新闻数量
        prefer_real: 是否优先使用真实数据
    
    Returns:
        List[NewsItem]: 新闻列表
    """
    if prefer_real:
        news = fetch_real_news(count)
        
        if not news:
            logger.warning("未获取到真实新闻")
        
        return news[:count]
    else:
        return fetch_mock_news(count)


# ============ 叙事分类 ============

def classify_narrative(text: str) -> NarrativeType:
    """
    根据文本内容分类叙事类型。
    
    Args:
        text: 新闻标题或内容
    
    Returns:
        NarrativeType: 叙事类型
    """
    text_lower = text.lower()
    
    geopolitics_keywords = [
        "战争", "冲突", "制裁", "局势", "紧张", "军事",
        "外交", "中东", "俄乌", "朝鲜", "伊朗", "以色列",
        "war", "conflict", "sanction", "tension",
    ]
    
    monetary_keywords = [
        "美联储", "央行", "利率", "降息", "加息", "通胀",
        "QE", "缩表", "货币", "政策", "fed", "rate",
        "inflation", "deflation", "就业", "非农",
    ]
    
    supply_keywords = [
        "矿业", "开采", "产量", "供应", "供给", "产能",
        "矿山", "物流", "罢工", "停产", "mine", "supply",
    ]
    
    retail_keywords = [
        "抢购", "抢金", "ETF", "流入", "流出", "恐慌",
        "投资者", "散户", "大妈", "fomo", "panic", "持仓",
    ]
    
    for kw in geopolitics_keywords:
        if kw in text_lower:
            return NarrativeType.GEOPOLITICS
    
    for kw in monetary_keywords:
        if kw in text_lower:
            return NarrativeType.MONETARY
    
    for kw in supply_keywords:
        if kw in text_lower:
            return NarrativeType.SUPPLY_CHAIN
    
    for kw in retail_keywords:
        if kw in text_lower:
            return NarrativeType.RETAIL_FOMO
    
    return NarrativeType.RETAIL_FOMO


# ============ 情绪分析 ============

def calculate_sentiment_score(text: str) -> int:
    """
    计算新闻对金价的情绪影响分数。
    
    分数范围 1-10：
    - 1-3: 利空黄金
    - 4-6: 中性
    - 7-10: 利多黄金
    """
    text_lower = text.lower()
    
    bullish_keywords = {
        "避险": 2, "紧张": 2, "危机": 2, "恐慌": 2,
        "降息": 2, "宽松": 1, "美元走弱": 2,
        "抢购": 1, "流入": 1, "增持": 1,
        "供应趋紧": 2, "停产": 2, "罢工": 1,
        "上涨": 1, "新高": 2, "突破": 1, "走高": 1,
        "战争": 2, "冲突": 2, "制裁": 1,
        "通胀": 1, "保值": 1, "看涨": 2,
    }
    
    bearish_keywords = {
        "加息": -2, "紧缩": -1, "美元走强": -2,
        "流出": -1, "减持": -1, "抛售": -2,
        "供应增加": -1, "投产": -1,
        "下跌": -1, "新低": -2, "跌破": -1, "走低": -1,
        "和平": -1, "缓和": -1, "停火": -1,
        "看跌": -2, "回落": -1,
    }
    
    score = 5
    
    for keyword, points in bullish_keywords.items():
        if keyword in text_lower:
            score += points
    
    for keyword, points in bearish_keywords.items():
        if keyword in text_lower:
            score += points
    
    return max(1, min(10, score))


# ============ 统计分析 ============

def get_narrative_dominance(news_list: List[NewsItem]) -> Dict[NarrativeType, float]:
    """计算各叙事类型的占比。"""
    if not news_list:
        return {}
    
    counts = {}
    for news in news_list:
        narrative = news.narrative
        counts[narrative] = counts.get(narrative, 0) + 1
    
    total = len(news_list)
    dominance = {k: (v / total) * 100 for k, v in counts.items()}
    
    return dict(sorted(dominance.items(), key=lambda x: x[1], reverse=True))


def get_dominant_narrative(news_list: List[NewsItem]) -> Optional[NarrativeType]:
    """获取当前的主导叙事。"""
    dominance = get_narrative_dominance(news_list)
    if dominance:
        return list(dominance.keys())[0]
    return None


def get_average_sentiment(news_list: List[NewsItem]) -> float:
    """计算新闻列表的平均情绪分数。"""
    if not news_list:
        return 5.0
    total = sum(news.sentiment_score for news in news_list)
    return round(total / len(news_list), 2)


def get_sentiment_label(score: float) -> str:
    """根据情绪分数返回情绪标签。"""
    if score >= 7:
        return "🟢 强烈看多"
    elif score >= 5.5:
        return "🟡 偏多"
    elif score >= 4.5:
        return "⚪ 中性"
    elif score >= 3:
        return "🟠 偏空"
    else:
        return "🔴 强烈看空"


def get_news_summary(news_list: List[NewsItem]) -> Dict:
    """
    获取新闻摘要统计。
    
    Returns:
        dict: 包含各项统计的字典
    """
    if not news_list:
        return {}
    
    real_count = sum(1 for n in news_list if n.is_real)
    mock_count = len(news_list) - real_count
    
    return {
        "total": len(news_list),
        "real_count": real_count,
        "mock_count": mock_count,
        "real_ratio": f"{real_count / len(news_list) * 100:.1f}%",
        "avg_sentiment": get_average_sentiment(news_list),
        "sentiment_label": get_sentiment_label(get_average_sentiment(news_list)),
        "dominant_narrative": get_dominant_narrative(news_list),
        "sources": list(set(n.source for n in news_list)),
    }


# ============ 模块测试 ============
if __name__ == "__main__":
    print("=== news_agent.py v2.0 模块测试 ===\n")
    
    # 获取真实新闻
    print("📰 获取真实新闻...")
    news_list = fetch_news(count=10, prefer_real=True)
    
    print(f"\n获取到 {len(news_list)} 条新闻:\n")
    for news in news_list[:8]:
        real_tag = "🟢" if news.is_real else "🟡"
        time_str = news.timestamp.strftime("%m-%d %H:%M")
        print(f"{real_tag} [{time_str}] {news.narrative.value}")
        print(f"   📌 {news.title[:60]}...")
        print(f"   📊 情绪: {news.sentiment_score}/10 | 来源: {news.source}")
        print()
    
    # 统计摘要
    summary = get_news_summary(news_list)
    print("=" * 50)
    print(f"📊 统计摘要:")
    print(f"   总数: {summary.get('total')} | 真实: {summary.get('real_count')} | 模拟: {summary.get('mock_count')}")
    print(f"   真实数据占比: {summary.get('real_ratio')}")
    print(f"   平均情绪: {summary.get('avg_sentiment')}/10 {summary.get('sentiment_label')}")
    print(f"   主导叙事: {summary.get('dominant_narrative', NarrativeType.RETAIL_FOMO).value}")
    print(f"   来源: {', '.join(summary.get('sources', []))}")
