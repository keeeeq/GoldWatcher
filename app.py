"""
app.py - GoldWatcher Pro 主仪表盘 (v2.0)

基于 Streamlit 构建的交互式黄金市场监控仪表盘。

启动方式:
    streamlit run app.py

功能:
    - 实时金银价格显示
    - 真实新闻获取与分析
    - 交互式知识图谱
    - AI 投资建议
"""

import streamlit as st
import plotly.graph_objects as go
from datetime import datetime
import streamlit.components.v1 as components

# 导入本地模块
from data_loader import (
    get_latest_price_info,
    fetch_gold_history,
    calculate_volatility,
)
from knowledge_engine import (
    extract_triples,
    build_graph,
    get_dominant_driver,
    get_graph_html_content,
    analyze_centrality,
)
from news_agent import (
    fetch_news,
    get_dominant_narrative,
    get_average_sentiment,
    get_sentiment_label,
    get_narrative_dominance,
    get_news_summary,
    NarrativeType,
)
from advisor import create_advisor, MarketAnalysis
from utils import (
    format_price,
    get_change_emoji,
    get_current_time_str,
    load_env,
)
from logger import get_logger

# 初始化日志
logger = get_logger("app")


# ============ 页面配置 ============

st.set_page_config(
    page_title="GoldWatcher Pro v2.0",
    page_icon="🏆",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 自定义 CSS 样式
st.markdown("""
<style>
    :root {
        --gold-primary: #f1c40f;
        --gold-dark: #d4a500;
        --bg-dark: #1a1a2e;
        --text-light: #eaeaea;
    }
    
    footer {visibility: hidden;}
    
    .big-price {
        font-size: 2.5rem;
        font-weight: bold;
        color: #f1c40f;
    }
    
    .change-up { color: #2ecc71; }
    .change-down { color: #e74c3c; }
    
    .advice-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border-radius: 12px;
        padding: 20px;
        border: 1px solid #333;
        margin: 10px 0;
    }
    
    .signal-strong-buy { color: #00ff88; font-weight: bold; }
    .signal-buy { color: #2ecc71; }
    .signal-hold { color: #f1c40f; }
    .signal-sell { color: #e67e22; }
    .signal-strong-sell { color: #e74c3c; font-weight: bold; }
    
    .real-news-tag {
        background: #2ecc71;
        color: white;
        padding: 2px 6px;
        border-radius: 4px;
        font-size: 0.7rem;
    }
    
    .mock-news-tag {
        background: #95a5a6;
        color: white;
        padding: 2px 6px;
        border-radius: 4px;
        font-size: 0.7rem;
    }
</style>
""", unsafe_allow_html=True)


# ============ 数据获取与缓存 ============
# 缓存 TTL 优化：减少不必要的重复请求

@st.cache_data(ttl=300)  # 5分钟缓存（日线数据无需频繁刷新）
def load_price_data():
    """获取并缓存价格数据。"""
    logger.info("加载价格数据...")
    return get_latest_price_info()


@st.cache_data(ttl=3600)  # 1小时缓存（历史数据很少变化）
def load_history_data(days: int = 30):
    """获取并缓存历史数据。"""
    logger.info(f"加载历史数据 (days={days})...")
    return fetch_gold_history(days)


@st.cache_data(ttl=600)  # 10分钟缓存（新闻更新不那么频繁）
def load_news_data(count: int = 15):
    """获取并缓存新闻数据。"""
    logger.info(f"加载新闻数据 (count={count})...")
    return fetch_news(count=count, prefer_real=True)


@st.cache_data(ttl=1800)  # 30分钟缓存（数据量大，增加缓存时间）
def generate_knowledge_graph_cached(_news_data: tuple):
    """
    生成知识图谱（带缓存）。
    Args:
        _news_data: tuple of (title, timestamp_str)
    """
    logger.info("生成知识图谱（LLM 调用）...")
    
    config = load_env()
    use_mock = config.get("use_mock_llm", True)
    
    # 提取标题用于 tripling
    news_titles = [item[0] for item in _news_data]
    triples = extract_triples(news_titles, use_mock=use_mock)
    
    # 重建简单的 NewsItem 对象用于时间权重计算
    class SimpleNews:
        def __init__(self, title, ts_str):
            self.title = title
            try:
                self.timestamp = datetime.fromisoformat(ts_str)
            except:
                self.timestamp = datetime.now()
    
    news_items_reconstructed = [SimpleNews(t, ts) for t, ts in _news_data]
    
    # 传递新闻对象给 build_graph 进行时间加权
    graph = build_graph(triples, news_items=news_items_reconstructed)
    
    # 将三元组转为可序列化格式
    triples_data = [(t[0], t[1], t[2]) for t in triples]
    
    # 将图转为边列表（需包含 weight 属性）
    edges_data = []
    for u, v, d in graph.edges(data=True):
        edges_data.append((u, v, d.get("relation", ""), d.get("weight", 1.0)))
        
    nodes_data = list(graph.nodes())
    
    return {
        "triples": triples_data,
        "edges": edges_data,
        "nodes": nodes_data,
    }


def get_graph_from_cache(cache_data):
    """从缓存数据重建 NetworkX 图。"""
    import networkx as nx
    graph = nx.DiGraph()
    graph.add_nodes_from(cache_data["nodes"])
    for item in cache_data["edges"]:
        # 兼容旧缓存格式 (u, v, rel) 和新格式 (u, v, rel, weight)
        if len(item) == 4:
            u, v, rel, w = item
            graph.add_edge(u, v, relation=rel, weight=w)
        else:
            u, v, rel = item
            graph.add_edge(u, v, relation=rel, weight=1.0)
    return graph


@st.cache_data(ttl=600)  # 10分钟缓存
def generate_analysis_cached(_price_info, _news_titles: tuple, sentiment, narrative, driver, volatility, _graph_cache):
    """
    生成投资建议（带缓存）。
    
    复用已缓存的图谱数据，避免重复调用 LLM。
    """
    logger.info("生成投资建议...")
    advisor = create_advisor(use_llm=True)
    
    # 从缓存重建图
    graph = get_graph_from_cache(_graph_cache)
    
    return advisor.analyze(
        price_info=_price_info,
        news_list=None,  # 不传递完整列表，已有其他数据
        graph=graph,
        sentiment_score=sentiment,
        dominant_narrative=narrative,
        dominant_driver=driver,
        volatility=volatility,
    )


# ============ 组件：顶部信息栏 ============

def render_header(price_info, news_list, graph, news_summary):
    """渲染顶部信息栏。"""
    dominant_narrative = get_dominant_narrative(news_list)
    narrative_text = dominant_narrative.value if dominant_narrative else "分析中..."
    driver = get_dominant_driver(graph) or "分析中..."
    avg_sentiment = get_average_sentiment(news_list)
    sentiment_label = get_sentiment_label(avg_sentiment)
    
    col1, col2, col3, col4 = st.columns([2, 2, 2, 1])
    
    with col1:
        if price_info.get("gold"):
            g = price_info["gold"]
            change_class = "change-up" if g["change"] >= 0 else "change-down"
            change_symbol = "+" if g["change"] >= 0 else ""
            emoji = get_change_emoji(g["change"])
            
            st.markdown(f"""
            <div>
                <span style="color: #aaa;">🥇 Au(T+D)</span><br>
                <span class="big-price">{format_price(g['price'])}</span>
                <span class="{change_class}">{emoji} {change_symbol}{g['change']:.2f}%</span>
            </div>
            """, unsafe_allow_html=True)
    
    with col2:
        if price_info.get("silver"):
            s = price_info["silver"]
            change_class = "change-up" if s["change"] >= 0 else "change-down"
            change_symbol = "+" if s["change"] >= 0 else ""
            emoji = get_change_emoji(s["change"])
            
            st.markdown(f"""
            <div>
                <span style="color: #aaa;">🥈 Ag(T+D)</span><br>
                <span style="font-size: 1.8rem; font-weight: bold; color: #c0c0c0;">{format_price(s['price'])}</span>
                <span class="{change_class}">{emoji} {change_symbol}{s['change']:.2f}%</span>
            </div>
            """, unsafe_allow_html=True)
    
    with col3:
        real_ratio = news_summary.get('real_ratio', '0%')
        st.markdown(f"""
        <div>
            <span style="color: #aaa;">🎯 主导叙事</span><br>
            <span style="font-size: 1.2rem; font-weight: bold;">{narrative_text}</span><br>
            <span style="color: #aaa; font-size: 0.9rem;">真实新闻: {real_ratio}</span>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown(f"""
        <div>
            <span style="color: #aaa;">💭 市场情绪</span><br>
            <span style="font-size: 1.5rem; font-weight: bold;">{avg_sentiment:.1f}/10</span><br>
            <span>{sentiment_label}</span>
        </div>
        """, unsafe_allow_html=True)


# ============ 组件：投资建议 ============

def render_advice(analysis: MarketAnalysis):
    """渲染投资建议区域。"""
    st.subheader("🤖 AI 投资建议")
    
    # 信号颜色
    signal_colors = {
        "强烈买入": "signal-strong-buy",
        "买入": "signal-buy",
        "持有": "signal-hold",
        "卖出": "signal-sell",
        "强烈卖出": "signal-strong-sell",
    }
    
    signal_text = analysis.signal.value
    for key, css_class in signal_colors.items():
        if key in signal_text:
            signal_class = css_class
            break
    else:
        signal_class = "signal-hold"
    
    # 顶部指标
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("交易信号", analysis.signal.value.split(" ")[1] if " " in analysis.signal.value else analysis.signal.value)
    
    with col2:
        st.metric("风险等级", analysis.risk_level.value.split(" ")[1] if " " in analysis.risk_level.value else analysis.risk_level.value)
    
    with col3:
        st.metric("置信度", f"{analysis.confidence}%")
    
    with col4:
        st.metric("建议仓位", analysis.position_suggestion)
    
    # 详细建议
    with st.expander("📋 详细分析报告", expanded=True):
        st.markdown(analysis.detailed_advice)
    
    # 影响因素
    with st.expander("📊 关键影响因素", expanded=False):
        for factor in analysis.factors:
            st.write(f"• {factor}")


# ============ 组件：知识图谱 ============

def render_knowledge_graph(graph):
    """渲染交互式知识图谱。"""
    st.subheader("🕸️ 市场叙事图谱")
    
    if graph.number_of_nodes() == 0:
        st.info("暂无足够数据生成知识图谱")
        return
    
    html_content = get_graph_html_content(graph)
    components.html(html_content, height=400, scrolling=False)
    
    with st.expander("📊 节点重要性排名", expanded=False):
        centrality = analyze_centrality(graph)
        for i, (node, score) in enumerate(list(centrality.items())[:5]):
            st.write(f"{i+1}. **{node}**: {score:.4f}")


# ============ 组件：价格走势图 ============

def render_price_chart(history_df, news_list):
    """渲染价格走势图。"""
    st.subheader("📈 价格走势")
    
    if history_df is None or history_df.empty:
        st.info("暂无历史数据")
        return
    
    fig = go.Figure()
    
    date_col = "日期" if "日期" in history_df.columns else history_df.columns[0]
    close_col = "收盘价" if "收盘价" in history_df.columns else "close"
    
    fig.add_trace(go.Scatter(
        x=history_df[date_col],
        y=history_df[close_col],
        mode='lines+markers',
        name='Au(T+D)',
        line=dict(color='#f1c40f', width=2),
        marker=dict(size=4),
        fill='tozeroy',
        fillcolor='rgba(241, 196, 15, 0.1)',
    ))
    
    # 添加事件标注
    high_impact_news = [n for n in news_list if n.sentiment_score >= 7 and n.is_real][:2]
    
    if high_impact_news and len(history_df) > 0:
        annotations = []
        for i, news in enumerate(high_impact_news):
            idx = min(i * 3, len(history_df) - 1)
            x_pos = history_df.iloc[-(idx+1)][date_col]
            y_pos = history_df.iloc[-(idx+1)][close_col]
            
            annotations.append(dict(
                x=x_pos,
                y=y_pos,
                text=f"📌 {news.title[:12]}...",
                showarrow=True,
                arrowhead=2,
                arrowcolor="#e94560",
                font=dict(size=9, color="#ffffff"),
                bgcolor="rgba(233, 69, 96, 0.8)",
                borderpad=3,
            ))
        
        fig.update_layout(annotations=annotations)
    
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        margin=dict(l=10, r=10, t=30, b=10),
        height=300,
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor='rgba(255,255,255,0.1)'),
        showlegend=False,
    )
    
    st.plotly_chart(fig, use_container_width=True)
    
    if close_col in history_df.columns:
        volatility = calculate_volatility(history_df[close_col])
        vol_color = "🔴" if volatility > 2 else "🟡" if volatility > 1 else "🟢"
        st.caption(f"📉 近期波动率: {vol_color} {volatility:.2f}%")


# ============ 组件：新闻列表 ============

def render_news_feed(news_list, news_summary):
    """渲染新闻列表。"""
    st.subheader("📰 实时新闻")
    
    if not news_list:
        st.info("暂无新闻数据")
        return
    
    # 数据来源统计
    st.caption(f"总计 {news_summary.get('total', 0)} 条 | 真实: {news_summary.get('real_count', 0)} | 模拟: {news_summary.get('mock_count', 0)}")
    
    dominance = get_narrative_dominance(news_list)
    
    col1, col2 = st.columns([3, 1])
    
    with col2:
        labels = [n.value for n in dominance.keys()]
        values = list(dominance.values())
        
        fig = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            hole=0.5,
            marker=dict(colors=['#e94560', '#0f3460', '#f1c40f', '#2ecc71']),
            textinfo='percent',
            textfont=dict(size=10),
        )])
        
        fig.update_layout(
            showlegend=False,
            margin=dict(l=0, r=0, t=0, b=0),
            height=150,
            paper_bgcolor='rgba(0,0,0,0)',
        )
        
        st.plotly_chart(fig, use_container_width=True)
        st.caption("叙事分布")
    
    with col1:
        for news in news_list[:10]:
            time_str = news.timestamp.strftime("%m-%d %H:%M")
            
            # 真实/模拟标签
            source_tag = f'<span class="real-news-tag">真实</span>' if news.is_real else f'<span class="mock-news-tag">模拟</span>'
            
            # 情绪分数颜色
            if news.sentiment_score >= 7:
                score_color = "#2ecc71"
            elif news.sentiment_score <= 3:
                score_color = "#e74c3c"
            else:
                score_color = "#f1c40f"
            
            st.markdown(f"""
            <div style="padding: 8px 0; border-bottom: 1px solid #333;">
                <span style="color: #888; font-size: 0.85rem;">{time_str}</span>
                {source_tag}
                <span style="background: rgba(255,255,255,0.1); padding: 2px 6px; border-radius: 4px; font-size: 0.8rem; margin-left: 5px;">{news.narrative.value}</span>
                <span style="float: right; color: {score_color}; font-weight: bold;">{news.sentiment_score}/10</span>
                <br>
                <span style="color: #eee;">{news.title[:80]}{'...' if len(news.title) > 80 else ''}</span>
                <span style="color: #666; font-size: 0.8rem; margin-left: 10px;">— {news.source}</span>
            </div>
            """, unsafe_allow_html=True)


# ============ 主函数 ============

def main():
    """主函数：渲染整个仪表盘。"""
    logger.info("GoldWatcher Pro v2.0 启动")
    
    # 标题
    st.markdown("""
    <h1 style="text-align: center; color: #f1c40f; margin-bottom: 5px;">
        🏆 GoldWatcher Pro <span style="font-size: 0.5em; color: #888;">v2.0</span>
    </h1>
    <p style="text-align: center; color: #888; margin-bottom: 20px;">
        真实数据 · AI 分析 · 投资建议
    </p>
    """, unsafe_allow_html=True)
    
    # 刷新按钮
    col_refresh, col_time = st.columns([1, 5])
    with col_refresh:
        if st.button("🔄 刷新数据"):
            st.cache_data.clear()
            st.rerun()
    with col_time:
        st.caption(f"最后更新: {get_current_time_str()}")
    
    st.markdown("<hr style='border-color: #333; margin: 10px 0;'>", unsafe_allow_html=True)
    
    # 加载数据 (带进度显示)
    with st.status("正在从全球市场获取数据...", expanded=True) as status:
        st.write("📊 获取实时金价 & 历史数据...")
        price_info = load_price_data()
        history_df = load_history_data(days=30)
        
        st.write("🌍 深度挖掘多源新闻 (100条大规模采集 + 时间加权)...")
        news_list = load_news_data(count=100)
        news_summary = get_news_summary(news_list)
        
        st.write("🧠 AI 构建时序知识图谱...")
        # 构造 (title, timestamp) 元组用于缓存键，并保留 news_titles 变量用于后续分析
        news_data_tuples = tuple((news.title, news.timestamp.isoformat()) for news in news_list)
        news_titles = tuple(news.title for news in news_list)
        
        # 生成知识图谱（带缓存，避免重复调用 LLM）
        graph_cache = generate_knowledge_graph_cached(news_data_tuples)
        graph = get_graph_from_cache(graph_cache)
        
        status.update(label="数据加载完成！", state="complete", expanded=False)
        
        # 计算分析所需数据
        avg_sentiment = get_average_sentiment(news_list)
        dominant_narrative = get_dominant_narrative(news_list)
        narrative_text = dominant_narrative.value if dominant_narrative else "未知"
        driver = get_dominant_driver(graph) or "未知"
        
        close_col = "收盘价" if history_df is not None and "收盘价" in history_df.columns else None
        volatility = calculate_volatility(history_df[close_col]) if close_col else 0.0
    
    # 顶部信息栏
    render_header(price_info, news_list, graph, news_summary)
    
    st.markdown("<hr style='border-color: #333; margin: 20px 0;'>", unsafe_allow_html=True)
    
    # 主内容区：2 列布局 (先展示分析过程)
    col_left, col_right = st.columns([1, 1])
    
    with col_left:
        render_knowledge_graph(graph)
    
    with col_right:
        render_price_chart(history_df, news_list)
    
    st.markdown("<hr style='border-color: #333; margin: 20px 0;'>", unsafe_allow_html=True)
    
    # 投资建议区域（作为总结论）
    with st.spinner("AI 分析中..."):
        analysis = generate_analysis_cached(
            price_info, news_titles, avg_sentiment, narrative_text, driver, volatility, graph_cache
        )
    
    render_advice(analysis)
    
    st.markdown("<hr style='border-color: #333; margin: 20px 0;'>", unsafe_allow_html=True)
    
    # 新闻列表
    render_news_feed(news_list, news_summary)
    
    # 页脚
    st.markdown("""
    <div style="text-align: center; color: #666; margin-top: 30px; padding: 20px;">
        <hr style='border-color: #333;'>
        <p>GoldWatcher Pro v2.0 | 数据来源: AkShare · 东方财富 · 新浪财经 · 财联社</p>
        <p style="font-size: 0.8rem;">⚠️ 本工具仅供学习研究，AI 建议不构成投资依据</p>
    </div>
    """, unsafe_allow_html=True)
    
    logger.info("页面渲染完成")


# ============ 入口 ============

if __name__ == "__main__":
    main()
