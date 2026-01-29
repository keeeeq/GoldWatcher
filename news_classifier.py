"""
news_classifier.py - 新闻智能分类模块

功能：
1. 使用 LLM 对新闻标题进行批量分类和情绪评分
2. 支持 SQLite 缓存，避免重复调用
3. 提供 Mock 回退机制
"""

import json
from typing import List, Tuple
from utils import load_env

# 叙事类型定义（保持与 news_agent.py 一致的字符串表示）
NARRATIVE_MAP = {
    "GEOPOLITICS": "🌍 地缘政治",
    "MONETARY": "🏦 货币政策",
    "SUPPLY_CHAIN": "🔗 供应链",
    "RETAIL_FOMO": "📈 散户情绪",
    "MARKET_MOVES": "📊 市场动态"
}

def classify_news_batch(news_titles: List[str]) -> List[Tuple[str, int]]:
    """
    批量分类新闻并评分。
    
    Args:
        news_titles: 新闻标题列表
    
    Returns:
        List[Tuple[str, int]]: [(叙事类型KEY, 情绪分数), ...]
        例如: [("GEOPOLITICS", 8), ("MARKET_MOVES", 5)]
    """
    # 尝试从缓存获取
    try:
        from cache import get_cache
        cache = get_cache()
    except ImportError:
        return _classify_news_mock(news_titles)
    
    results = [None] * len(news_titles)
    uncached_indices = []
    uncached_titles = []
    
    # 检查缓存
    for i, title in enumerate(news_titles):
        key = f"llm:classify:{title}"
        cached_result = cache.get(key)
        if cached_result:
            results[i] = cached_result
        else:
            uncached_indices.append(i)
            uncached_titles.append(title)
    
    if not uncached_titles:
        return results
        
    print(f"🤖 调用 LLM 分类 {len(uncached_titles)} 条新闻...")
    
    # 构造 Prompt
    prompt = f"""
    请对以下财经新闻进行分类和情绪评分。
    
    分类选项：
    - GEOPOLITICS (地缘政治：战争、制裁、外交)
    - MONETARY (货币政策：美联储、利率、通胀)
    - SUPPLY_CHAIN (供应链：矿业、产能、进出口)
    - RETAIL_FOMO (散户情绪：抢购、ETF、恐慌)
    - MARKET_MOVES (市场动态：金价涨跌、收盘、个股异动、行情播报)
    
    情绪评分：1-10分，1=极度利空黄金，10=极度利多黄金，5=中性。
    
    新闻列表：
    {json.dumps(uncached_titles, ensure_ascii=False)}
    
    请严格按照 JSON 列表格式返回结果，不包含Markdown标记，顺序与输入一致。
    格式示例：[["GEOPOLITICS", 8], ["MARKET_MOVES", 5]]
    注意：必须返回一个包含 {len(uncached_titles)} 个元素的列表。
    """
    
    try:
        from openai import OpenAI
        config = load_env()
        
        if config["dashscope_api_key"]:
            client = OpenAI(api_key=config["dashscope_api_key"], base_url=config["dashscope_base_url"])
            model = config["dashscope_model"]
        elif config["openai_api_key"]:
             client = OpenAI(api_key=config["openai_api_key"], base_url=config["openai_base_url"])
             model = "gpt-3.5-turbo"
        else:
            # 回退到 Mock
            return _fill_uncached(results, uncached_indices, _classify_news_mock(uncached_titles))
            
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个金融新闻分析助手。请只返回 JSON 数组，不要返回其他内容。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        
        content = response.choices[0].message.content.strip()
        # 清理可能的 markdown 标记
        content = content.replace("```json", "").replace("```", "").strip()
        
        try:
            llm_results = json.loads(content)
        except json.JSONDecodeError:
            print(f"❌ LLM 返回非 JSON 格式: {content[:50]}...")
            return _fill_uncached(results, uncached_indices, _classify_news_mock(uncached_titles))
        
        # 填充结果并缓存
        if isinstance(llm_results, list):
            for i, llm_res in enumerate(llm_results):
                if i >= len(uncached_indices): break
                
                orig_idx = uncached_indices[i]
                
                # 验证格式
                if isinstance(llm_res, list) and len(llm_res) >= 2:
                    cat, score = llm_res[0], int(llm_res[1])
                    # 验证 category 是否有效
                    if cat not in NARRATIVE_MAP:
                         cat = "MARKET_MOVES"
                    
                    results[orig_idx] = (cat, score)
                    
                    # 写入缓存 (24小时)
                    key = f"llm:classify:{uncached_titles[i]}"
                    cache.set(key, (cat, score), ttl=86400)
                else:
                    results[orig_idx] = ("MARKET_MOVES", 5)
        else:
             return _fill_uncached(results, uncached_indices, _classify_news_mock(uncached_titles))

    except Exception as e:
        print(f"❌ LLM 分类失败: {e}")
        return _fill_uncached(results, uncached_indices, _classify_news_mock(uncached_titles))
            
    # 如果还有没填充的（LLM 返回少于预期）
    results = _fill_uncached(results, uncached_indices, _classify_news_mock(uncached_titles), overwrite=False)
             
    return results

def _fill_uncached(full_results, indices, new_values, overwrite=True):
    """辅助函数：填充未缓存的结果。"""
    for i, idx in enumerate(indices):
        if i < len(new_values):
            if full_results[idx] is None or overwrite:
                full_results[idx] = new_values[i]
    # 填充剩余所有的 None
    for i in range(len(full_results)):
        if full_results[i] is None:
             full_results[i] = ("MARKET_MOVES", 5)
    return full_results

def _classify_news_mock(titles: List[str]) -> List[Tuple[str, int]]:
    """Mock 分类规则（作为 LLM 失败的备选）。"""
    results = []
    for t in titles:
        if any(w in t for w in ["战争", "冲突", "制裁", "中东", "乌克兰"]):
            results.append(("GEOPOLITICS", 7))
        elif any(w in t for w in ["美联储", "利率", "CPI", "通胀", "降息", "加息"]):
            results.append(("MONETARY", 6))
        elif any(w in t for w in ["涨停", "收盘", "大涨", "下跌", "走强", "新高", "回调"]):
            results.append(("MARKET_MOVES", 5))
        elif any(w in t for w in ["ETF", "增持", "减持"]):
            results.append(("RETAIL_FOMO", 5))
        else:
            results.append(("MARKET_MOVES", 5)) # 默认为市场动态，而不是散户情绪
    return results
