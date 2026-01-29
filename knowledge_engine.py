"""
knowledge_engine.py - 知识图谱引擎（核心模块）

功能：
1. 从新闻标题中提取因果关系三元组（Subject, Predicate, Object）
2. 使用 NetworkX 构建有向知识图谱
3. 通过 PageRank 算法识别"主驱动因素"
4. 使用 PyVis 生成可交互的图谱可视化
"""

import json
import os
from typing import List, Tuple, Dict, Optional, Union, Any
import networkx as nx
from pyvis.network import Network
from datetime import datetime
import math

from utils import load_env
from cache import get_cached_llm_triples, cache_llm_triples # Assuming cache module is always available now

# 三元组类型定义：(主体, 关系, 客体)
Triple = Tuple[str, str, str]


# ============ 三元组提取 ============

def extract_triples(news_list: List[str], use_mock: bool = False) -> List[Triple]:
    """
    从新闻中提取三元组。
    """
    config = load_env()
    
    # 检查缓存（使用标题列表作为 Key）
    cache_key_tuple = tuple(news_list)
    cached_triples = get_cached_llm_triples(cache_key_tuple)
    if cached_triples and not use_mock:
        print("📦 使用缓存的三元组数据")
        return cached_triples
    
    # 调用实际提取函数
    if use_mock or config.get("use_mock_llm"):
        result = _extract_triples_mock(news_list)
    else:
        result = _extract_triples_llm(news_list)
    
    # 保存到 SQLite 缓存
    if result:
        cache_llm_triples(cache_key_tuple, result, ttl=3600)
        print("💾 三元组已保存到缓存")
    
    return result


def _extract_triples_mock(news_list: List[str]) -> List[Triple]:
    """
    Mock 模式：根据预定义规则提取三元组。
    
    用于演示和测试，无需 LLM API。
    """
    # 预定义的关键词 -> 三元组映射
    # 模拟 LLM 的提取结果
    keyword_triples = {
        "中东": [
            ("中东局势", "引发", "地缘风险"),
            ("地缘风险", "推升", "避险需求"),
            ("避险需求", "利好", "金价"),
        ],
        "战争": [
            ("战争风险", "加剧", "不确定性"),
            ("不确定性", "提升", "黄金吸引力"),
        ],
        "美联储": [
            ("美联储政策", "影响", "美元走势"),
            ("美元走势", "反向影响", "金价"),
        ],
        "利率": [
            ("利率预期", "决定", "持有成本"),
            ("持有成本", "影响", "黄金需求"),
        ],
        "降息": [
            ("降息预期", "削弱", "美元"),
            ("美元走弱", "支撑", "金价"),
        ],
        "加息": [
            ("加息预期", "提振", "美元"),
            ("美元走强", "打压", "金价"),
        ],
        "通胀": [
            ("通胀预期", "增强", "保值需求"),
            ("保值需求", "利好", "黄金"),
        ],
        "央行": [
            ("央行购金", "增加", "黄金需求"),
            ("黄金需求", "支撑", "金价"),
        ],
        "供应": [
            ("供应变化", "影响", "市场供需"),
            ("市场供需", "决定", "金价走势"),
        ],
        "矿业": [
            ("矿业产量", "影响", "黄金供给"),
            ("黄金供给", "影响", "市场价格"),
        ],
        "抢购": [
            ("散户抢购", "反映", "市场情绪"),
            ("市场情绪", "短期影响", "金价"),
        ],
        "恐慌": [
            ("市场恐慌", "推动", "避险买盘"),
            ("避险买盘", "推高", "金价"),
        ],
        "上涨": [
            ("价格上涨", "吸引", "跟风买入"),
        ],
        "下跌": [
            ("价格下跌", "引发", "抄底买入"),
        ],
    }
    
    all_triples = []
    
    for news in news_list:
        news_lower = news.lower()
        matched = False
        
        # 遍历关键词，匹配则添加对应三元组
        for keyword, triples in keyword_triples.items():
            if keyword in news or keyword.lower() in news_lower:
                all_triples.extend(triples)
                matched = True
        
        # 如果没有匹配，生成通用三元组
        if not matched:
            all_triples.append(("市场消息", "影响", "投资者情绪"))
            all_triples.append(("投资者情绪", "波动", "金价"))
    
    # 去重
    return list(set(all_triples))


def _extract_triples_llm(news_list: List[str]) -> List[Triple]:
    """
    LLM 模式：调用大模型 API 提取三元组。
    
    支持的 API（按优先级）：
    1. 阿里云百炼 (通义千问)
    2. OpenAI
    3. DeepSeek
    """
    config = load_env()
    
    # 构建提示词
    prompt = _build_extraction_prompt(news_list)
    
    try:
        from openai import OpenAI
        
        # 按优先级选择 API
        if config["dashscope_api_key"]:
            # 阿里云百炼 (通义千问) - 优先使用
            client = OpenAI(
                api_key=config["dashscope_api_key"],
                base_url=config["dashscope_base_url"],
            )
            model = config["dashscope_model"]
            print(f"🤖 使用阿里云百炼: {model}")
        elif config["openai_api_key"]:
            client = OpenAI(
                api_key=config["openai_api_key"],
                base_url=config["openai_base_url"],
            )
            model = "gpt-3.5-turbo"
            print(f"🤖 使用 OpenAI: {model}")
        elif config["deepseek_api_key"]:
            client = OpenAI(
                api_key=config["deepseek_api_key"],
                base_url=config["deepseek_base_url"],
            )
            model = "deepseek-chat"
            print(f"🤖 使用 DeepSeek: {model}")
        else:
            print("⚠️ 未配置任何 API Key，回退到 Mock 模式")
            return _extract_triples_mock(news_list)
        
        # 调用 API
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "你是一个金融新闻分析专家，擅长提取因果关系。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
        )
        
        # 解析响应
        result_text = response.choices[0].message.content
        triples = _parse_llm_response(result_text)
        
        if triples:
            print(f"✅ LLM 成功提取 {len(triples)} 个三元组")
            return triples
        else:
            print("⚠️ LLM 返回为空，回退到 Mock 模式")
            return _extract_triples_mock(news_list)
        
    except Exception as e:
        print(f"⚠️ LLM 调用失败: {e}")
        print("🔄 回退到 Mock 模式")
        return _extract_triples_mock(news_list)


def _build_extraction_prompt(news_list: List[str]) -> str:
    """构建三元组提取的提示词（优化版）。"""
    news_text = "\n".join([f"- {news}" for news in news_list])
    
    return f"""请从以下金融新闻标题中提取关键的因果关系网络。
    
目标是构建一个精简的知识图谱，节点必须是**简短的实体**。

新闻列表：
{news_text}

请提取格式为 (主体, 关系, 客体) 的三元组。

### 严格约束：
1. **实体标准化**：主体和客体必须是**简短的名词**（建议2-4个字），禁止包含"上涨"、"下跌"等动词。
   - ❌ 错误：("金价上涨", "引发", "买盘")
   - ✅ 正确：("金价", "上涨引发", "买盘") 或 ("金价", "利好", "市场情绪")
   
2. **核心实体对齐**：请尽量复用以下核心词汇，以确保图谱连通：
   - [金价, 美元, 美联储, 通胀, 避险情绪, 战争, 央行, 利率, 股市, 原油]

3. **关系动词**：关系词应表达方向或影响（如：推高、打压、利好、利空、导致）。

4. **合并同类项**：如果多条新闻都提到同一点，请提取为强关联。

### 输出格式：
只返回一个 JSON 数组，不要包含 Markdown 标记或其他文字。
示例：
[
    ["中东局势", "推高", "避险情绪"],
    ["避险情绪", "支撑", "金价"],
    ["美联储", "暗示", "降息"],
    ["降息", "利空", "美元"],
    ["美元", "负相关", "金价"]
]"""


def _parse_llm_response(response_text: str) -> List[Triple]:
    """解析 LLM 返回的 JSON 格式三元组。"""
    try:
        # 尝试提取 JSON 部分
        start = response_text.find("[")
        end = response_text.rfind("]") + 1
        
        if start != -1 and end > start:
            json_str = response_text[start:end]
            triples_raw = json.loads(json_str)
            
            # 转换为元组列表
            return [(t[0], t[1], t[2]) for t in triples_raw if len(t) >= 3]
    
    except json.JSONDecodeError as e:
        print(f"⚠️ JSON 解析失败: {e}")
    
    return []


# ============ 图谱构建 ============

def build_graph(triples: List[Triple], news_items: List[Any] = None) -> nx.DiGraph:
    """
    从三元组列表构建有向知识图谱，并计算时间权重。
    
    Args:
        triples: 三元组列表
        news_items: 原始新闻对象列表（用于计算时间权重），如果为 None 则使用默认权重
    
    Returns:
        nx.DiGraph: NetworkX 有向图对象
    """
    G = nx.DiGraph()
    now = datetime.now()
    
    # 预计算每条新闻的时间权重
    news_weights = {}
    if news_items:
        for news in news_items:
            # 指数衰减公式: w = e^(-lambda * hours_diff)
            # lambda = 0.1 意味着约 7 小时权重减半
            try:
                # 兼容 NewsItem 对象和字典
                ts = news.timestamp if hasattr(news, "timestamp") else news.get("timestamp")
                title = news.title if hasattr(news, "title") else news.get("title")
                
                if isinstance(ts, str):
                    try:
                        ts = datetime.fromisoformat(ts)
                    except:
                        ts = now
                
                # 计算小时差
                if ts:
                    time_diff = (now - ts).total_seconds() / 3600.0
                    weight = math.exp(-0.1 * max(0, time_diff))
                    news_weights[title] = weight
            except Exception:
                pass
    
    for subject, predicate, obj in triples:
        # 添加节点
        if not G.has_node(subject):
            G.add_node(subject, type=_classify_entity(subject))
        if not G.has_node(obj):
            G.add_node(obj, type=_classify_entity(obj))
        
        # 计算边的权重
        edge_weight = 1.0
        
        if news_weights:
            # 策略：如果新闻标题包含主体或客体，则该新闻贡献权重
            # 取相关新闻中权重的最大值（代表最新热度）
            related_weights = []
            for title, w in news_weights.items():
                if subject in title or obj in title:
                    related_weights.append(w)
            
            if related_weights:
                # 基础分 0.5 + 时间权重
                edge_weight = 0.5 + max(related_weights)
        
        # 添加边（如果边已存在，更新权重）
        if G.has_edge(subject, obj):
            # 保留较大的权重
            current_w = G[subject][obj].get('weight', 1.0)
            G[subject][obj]['weight'] = max(current_w, edge_weight)
        else:
            G.add_edge(subject, obj, relation=predicate, weight=edge_weight)
    
    return G


def _classify_entity(entity: str) -> str:
    """对实体进行分类。"""
    asset_keywords = ["金价", "黄金", "美元", "白银", "价格", "原油", "股市"]
    factor_keywords = ["需求", "情绪", "预期", "吸引力", "买盘", "成本", "利率", "通胀"]
    
    entity_lower = entity.lower()
    
    for kw in asset_keywords:
        if kw in entity_lower:
            return "asset"
    
    for kw in factor_keywords:
        if kw in entity_lower:
            return "factor"
    
    return "event"


# ============ 中心性分析 ============

def analyze_centrality(graph: nx.DiGraph) -> Dict[str, float]:
    """
    使用 PageRank 算法分析节点重要性，考虑边的权重 (Time Decay)。
    
    Args:
        graph: NetworkX 有向图
    
    Returns:
        Dict[str, float]: 节点名称 -> PageRank 分数
    """
    if graph.number_of_nodes() == 0:
        return {}
    
    try:
        # 使用 weight 参数进行加权 PageRank
        # weight='weight' 表示边的权重属性名为 'weight'
        pagerank = nx.pagerank(graph, alpha=0.85, weight='weight')
        
        # 按分数降序排列
        sorted_pr = dict(sorted(pagerank.items(), key=lambda x: x[1], reverse=True))
        return sorted_pr
    except Exception as e:
        print(f"⚠️ PageRank 计算失败: {e}")
        return {}


def get_dominant_driver(graph: nx.DiGraph) -> Optional[str]:
    """
    获取图谱中的"主驱动因素"（PageRank 最高的节点）。
    
    Args:
        graph: NetworkX 有向图
    
    Returns:
        str: 主驱动因素名称，如果图谱为空则返回 None
    """
    centrality = analyze_centrality(graph)
    
    if centrality:
        return list(centrality.keys())[0]
    return None


# ============ 图谱可视化 ============

def render_graph_html(
    graph: nx.DiGraph,
    output_path: str = "knowledge_graph.html",
    height: str = "500px",
    width: str = "100%",
) -> str:
    """
    使用 PyVis 将知识图谱渲染为交互式 HTML。
    
    Args:
        graph: NetworkX 有向图
        output_path: 输出 HTML 文件路径
        height: 图谱高度
        width: 图谱宽度
    
    Returns:
        str: 生成的 HTML 文件路径
    """
    # 创建 PyVis 网络
    net = Network(
        height=height,
        width=width,
        directed=True,
        notebook=False,
        bgcolor="#1a1a2e",  # 深色背景
        font_color="white",
    )
    
    # 节点颜色映射
    color_map = {
        "event": "#e94560",   # 红色 - 事件
        "factor": "#0f3460",  # 蓝色 - 因素
        "asset": "#f1c40f",   # 金色 - 资产
    }
    
    # 添加节点
    for node in graph.nodes():
        node_type = graph.nodes[node].get("type", "event")
        color = color_map.get(node_type, "#6c757d")
        
        # 根据入度调整节点大小（被指向越多，越重要）
        size = 20 + graph.in_degree(node) * 5
        
        net.add_node(
            node,
            label=node,
            color=color,
            size=size,
            title=f"{node}\n类型: {node_type}",
        )
    
    # 添加边
    for source, target in graph.edges():
        relation = graph.edges[source, target].get("relation", "")
        net.add_edge(
            source,
            target,
            title=relation,
            label=relation,
            color="#aaaaaa",
            arrows="to",
        )
    
    # 配置物理引擎
    net.set_options("""
    {
        "nodes": {
            "font": {"size": 14, "face": "Microsoft YaHei"}
        },
        "edges": {
            "font": {"size": 10, "face": "Microsoft YaHei"},
            "smooth": {"type": "curvedCW", "roundness": 0.2}
        },
        "physics": {
            "forceAtlas2Based": {
                "gravitationalConstant": -50,
                "centralGravity": 0.01,
                "springLength": 100
            },
            "solver": "forceAtlas2Based"
        }
    }
    """)
    
    # 生成 HTML
    net.save_graph(output_path)
    
    return output_path


def get_graph_html_content(graph: nx.DiGraph) -> str:
    """
    获取图谱的 HTML 内容（用于 Streamlit 嵌入）。
    
    Args:
        graph: NetworkX 有向图
    
    Returns:
        str: HTML 内容字符串
    """
    import tempfile
    
    # 生成临时文件
    with tempfile.NamedTemporaryFile(mode="w", suffix=".html", delete=False) as f:
        temp_path = f.name
    
    render_graph_html(graph, temp_path)
    
    # 读取 HTML 内容
    with open(temp_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    
    # 删除临时文件
    os.unlink(temp_path)
    
    return html_content


# ============ 模块测试 ============
if __name__ == "__main__":
    print("=== knowledge_engine.py 模块测试 ===\n")
    
    # 测试新闻列表
    test_news = [
        "中东局势紧张，避险情绪升温推动金价上涨",
        "美联储暗示可能降息，美元走弱",
        "央行持续增持黄金储备",
        "通胀数据超预期，保值需求增加",
    ]
    
    print("📰 测试新闻:")
    for news in test_news:
        print(f"  - {news}")
    
    # 提取三元组
    print("\n🔍 提取三元组...")
    triples = extract_triples(test_news, use_mock=True)
    print(f"提取到 {len(triples)} 个三元组:")
    for t in triples[:5]:  # 只显示前 5 个
        print(f"  ({t[0]}) --[{t[1]}]--> ({t[2]})")
    
    # 构建图谱
    print("\n🕸️ 构建知识图谱...")
    graph = build_graph(triples)
    print(f"图谱包含 {graph.number_of_nodes()} 个节点, {graph.number_of_edges()} 条边")
    
    # 分析中心性
    print("\n📊 分析节点重要性 (PageRank)...")
    centrality = analyze_centrality(graph)
    print("Top 5 重要节点:")
    for i, (node, score) in enumerate(list(centrality.items())[:5]):
        print(f"  {i+1}. {node}: {score:.4f}")
    
    # 获取主驱动因素
    driver = get_dominant_driver(graph)
    print(f"\n🎯 今日主驱动因素: {driver}")
    
    # 生成可视化
    print("\n🖼️ 生成可视化...")
    html_path = render_graph_html(graph, "test_knowledge_graph.html")
    print(f"已生成: {html_path}")
    print("请在浏览器中打开查看交互式图谱。")
