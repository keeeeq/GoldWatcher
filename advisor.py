"""
advisor.py - 投资建议模块

功能：
1. 综合分析市场数据（价格、新闻、图谱）
2. 使用 LLM 生成自然语言投资建议
3. 计算风险等级和仓位建议
4. 提供多维度市场评估

⚠️ 免责声明：本模块生成的建议仅供参考，不构成投资依据。
"""

import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

import networkx as nx

from logger import get_logger, log_exception
from utils import load_env

# 初始化日志
logger = get_logger("advisor")


class RiskLevel(Enum):
    """风险等级枚举。"""
    LOW = "🟢 低风险"
    MEDIUM = "🟡 中等风险"
    HIGH = "🔴 高风险"


class SignalType(Enum):
    """信号类型枚举。"""
    STRONG_BUY = "🚀 强烈买入"
    BUY = "📈 买入"
    HOLD = "➡️ 持有观望"
    SELL = "📉 卖出"
    STRONG_SELL = "💥 强烈卖出"


@dataclass
class MarketAnalysis:
    """
    市场分析结果数据类。
    
    Attributes:
        timestamp: 分析时间
        signal: 交易信号
        risk_level: 风险等级
        confidence: 置信度 (0-100)
        position_suggestion: 建议仓位百分比
        summary: 分析摘要
        detailed_advice: 详细建议 (LLM 生成)
        factors: 影响因素列表
        price_info: 价格信息
        sentiment_score: 情绪分数
        dominant_narrative: 主导叙事
        dominant_driver: 主驱动因素
    """
    timestamp: datetime
    signal: SignalType
    risk_level: RiskLevel
    confidence: int
    position_suggestion: str
    summary: str
    detailed_advice: str
    factors: List[str]
    price_info: Optional[Dict] = None
    sentiment_score: float = 5.0
    dominant_narrative: str = ""
    dominant_driver: str = ""


class MarketAdvisor:
    """
    市场顾问类：综合分析并生成投资建议。
    """
    
    def __init__(self, use_llm: bool = True):
        """
        初始化市场顾问。
        
        Args:
            use_llm: 是否使用 LLM 生成详细建议
        """
        self.use_llm = use_llm
        self.config = load_env()
        logger.info(f"MarketAdvisor 初始化完成 (LLM: {use_llm})")
    
    def analyze(
        self,
        price_info: Dict,
        news_list: List,
        graph: nx.DiGraph,
        sentiment_score: float,
        dominant_narrative: str,
        dominant_driver: str,
        volatility: float = 0.0,
    ) -> MarketAnalysis:
        """
        执行综合市场分析。
        
        Args:
            price_info: 价格信息字典
            news_list: 新闻列表
            graph: 知识图谱
            sentiment_score: 平均情绪分数
            dominant_narrative: 主导叙事
            dominant_driver: 主驱动因素
            volatility: 波动率
        
        Returns:
            MarketAnalysis: 分析结果
        """
        logger.info("开始执行市场综合分析...")
        
        # 1. 计算各维度得分
        price_score = self._analyze_price(price_info)
        sentiment_score_normalized = self._normalize_sentiment(sentiment_score)
        graph_score = self._analyze_graph(graph, dominant_driver)
        narrative_score = self._analyze_narrative(dominant_narrative)
        
        # 2. 综合评分 (加权平均)
        weights = {
            "price": 0.25,
            "sentiment": 0.30,
            "graph": 0.25,
            "narrative": 0.20,
        }
        
        total_score = (
            price_score * weights["price"] +
            sentiment_score_normalized * weights["sentiment"] +
            graph_score * weights["graph"] +
            narrative_score * weights["narrative"]
        )
        
        logger.info(f"综合评分: {total_score:.2f} (价格:{price_score:.1f}, 情绪:{sentiment_score_normalized:.1f}, 图谱:{graph_score:.1f}, 叙事:{narrative_score:.1f})")
        
        # 3. 确定交易信号
        signal = self._determine_signal(total_score)
        
        # 4. 评估风险等级
        risk_level = self._assess_risk(volatility, sentiment_score, news_list)
        
        # 5. 计算置信度
        confidence = self._calculate_confidence(
            price_score, sentiment_score_normalized, graph_score, narrative_score
        )
        
        # 6. 建议仓位
        position = self._suggest_position(signal, risk_level, confidence)
        
        # 7. 收集影响因素
        factors = self._collect_factors(
            price_info, sentiment_score, dominant_narrative, dominant_driver, volatility
        )
        
        # 8. 生成摘要
        summary = self._generate_summary(signal, risk_level, factors[:3])
        
        # 9. 生成详细建议 (LLM)
        if self.use_llm:
            detailed_advice = self._generate_llm_advice(
                price_info, sentiment_score, dominant_narrative, 
                dominant_driver, signal, risk_level, factors
            )
        else:
            detailed_advice = self._generate_rule_advice(signal, risk_level, factors)
        
        analysis = MarketAnalysis(
            timestamp=datetime.now(),
            signal=signal,
            risk_level=risk_level,
            confidence=confidence,
            position_suggestion=position,
            summary=summary,
            detailed_advice=detailed_advice,
            factors=factors,
            price_info=price_info,
            sentiment_score=sentiment_score,
            dominant_narrative=dominant_narrative,
            dominant_driver=dominant_driver,
        )
        
        logger.info(f"分析完成: {signal.value} | {risk_level.value} | 置信度: {confidence}%")
        
        return analysis
    
    def _analyze_price(self, price_info: Dict) -> float:
        """分析价格信号 (返回 1-10 分)。"""
        if not price_info or not price_info.get("gold"):
            return 5.0
        
        gold = price_info["gold"]
        change = gold.get("change", 0)
        
        # 根据涨跌幅评分
        if change > 2:
            return 8.0  # 大涨，可能有追高风险
        elif change > 0.5:
            return 7.0  # 小涨，趋势向好
        elif change > -0.5:
            return 5.0  # 震荡
        elif change > -2:
            return 4.0  # 小跌，可能是买点
        else:
            return 3.0  # 大跌，等待企稳
    
    def _normalize_sentiment(self, sentiment: float) -> float:
        """归一化情绪分数。"""
        return sentiment  # 已经是 1-10
    
    def _analyze_graph(self, graph: nx.DiGraph, dominant_driver: str) -> float:
        """分析知识图谱信号。"""
        if not graph or graph.number_of_nodes() == 0:
            return 5.0
        
        # 根据主驱动因素评估
        bullish_drivers = ["避险需求", "地缘风险", "降息预期", "通胀预期", "央行购金", "黄金需求"]
        bearish_drivers = ["美元走强", "加息预期", "风险偏好"]
        
        if any(kw in dominant_driver for kw in bullish_drivers):
            return 7.5
        elif any(kw in dominant_driver for kw in bearish_drivers):
            return 3.5
        else:
            return 5.0
    
    def _analyze_narrative(self, narrative: str) -> float:
        """分析叙事类型信号。"""
        if "地缘政治" in narrative:
            return 7.5  # 地缘风险利多黄金
        elif "货币政策" in narrative:
            return 5.5  # 取决于方向
        elif "供应链" in narrative:
            return 6.0  # 略微利多
        elif "散户情绪" in narrative:
            return 5.0  # 中性
        else:
            return 5.0
    
    def _determine_signal(self, score: float) -> SignalType:
        """根据综合评分确定交易信号。"""
        if score >= 7.5:
            return SignalType.STRONG_BUY
        elif score >= 6.0:
            return SignalType.BUY
        elif score >= 4.5:
            return SignalType.HOLD
        elif score >= 3.0:
            return SignalType.SELL
        else:
            return SignalType.STRONG_SELL
    
    def _assess_risk(self, volatility: float, sentiment: float, news_list: List) -> RiskLevel:
        """评估风险等级。"""
        risk_score = 0
        
        # 波动率因素
        if volatility > 2:
            risk_score += 2
        elif volatility > 1:
            risk_score += 1
        
        # 情绪极端化
        if sentiment >= 8 or sentiment <= 2:
            risk_score += 1
        
        # 新闻密度
        if news_list and len(news_list) > 15:
            risk_score += 1
        
        if risk_score >= 3:
            return RiskLevel.HIGH
        elif risk_score >= 1:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW
    
    def _calculate_confidence(self, *scores) -> int:
        """计算置信度 (信号一致性)。"""
        scores = [s for s in scores if s is not None]
        if not scores:
            return 50
        
        avg = sum(scores) / len(scores)
        std = (sum((s - avg) ** 2 for s in scores) / len(scores)) ** 0.5
        
        # 标准差越小，一致性越高，置信度越高
        if std < 1:
            confidence = 85
        elif std < 2:
            confidence = 70
        elif std < 3:
            confidence = 55
        else:
            confidence = 40
        
        return confidence
    
    def _suggest_position(self, signal: SignalType, risk: RiskLevel, confidence: int) -> str:
        """建议仓位。"""
        base_positions = {
            SignalType.STRONG_BUY: 80,
            SignalType.BUY: 60,
            SignalType.HOLD: 40,
            SignalType.SELL: 20,
            SignalType.STRONG_SELL: 10,
        }
        
        base = base_positions.get(signal, 40)
        
        # 风险调整
        if risk == RiskLevel.HIGH:
            base = int(base * 0.6)
        elif risk == RiskLevel.MEDIUM:
            base = int(base * 0.8)
        
        # 置信度调整
        if confidence < 50:
            base = int(base * 0.8)
        
        return f"{base}%"
    
    def _collect_factors(self, price_info, sentiment, narrative, driver, volatility) -> List[str]:
        """收集影响因素。"""
        factors = []
        
        if price_info and price_info.get("gold"):
            change = price_info["gold"].get("change", 0)
            if change > 0:
                factors.append(f"金价上涨 {change:.2f}%")
            elif change < 0:
                factors.append(f"金价下跌 {change:.2f}%")
        
        if sentiment >= 7:
            factors.append("市场情绪偏多")
        elif sentiment <= 4:
            factors.append("市场情绪偏空")
        
        if narrative:
            factors.append(f"主导叙事: {narrative}")
        
        if driver:
            factors.append(f"核心驱动: {driver}")
        
        if volatility > 1.5:
            factors.append(f"波动率较高 ({volatility:.2f}%)")
        
        return factors
    
    def _generate_summary(self, signal: SignalType, risk: RiskLevel, factors: List[str]) -> str:
        """生成简短摘要。"""
        factor_text = "，".join(factors[:2]) if factors else "综合因素"
        return f"{signal.value} | {risk.value} | {factor_text}"
    
    def _generate_rule_advice(self, signal: SignalType, risk: RiskLevel, factors: List[str]) -> str:
        """基于规则生成建议（不使用 LLM）。"""
        advice_templates = {
            SignalType.STRONG_BUY: "当前市场多头信号明显，建议积极布局黄金多头仓位。",
            SignalType.BUY: "市场情绪偏向乐观，可考虑逢低买入黄金。",
            SignalType.HOLD: "当前市场信号不明确，建议保持现有仓位观望。",
            SignalType.SELL: "市场出现一定空头信号，建议减少黄金持仓。",
            SignalType.STRONG_SELL: "市场空头压力较大，建议离场观望或做空。",
        }
        
        base_advice = advice_templates.get(signal, "建议保持观望。")
        
        risk_advice = {
            RiskLevel.HIGH: "\n\n⚠️ 当前市场波动较大，请控制仓位，设置止损。",
            RiskLevel.MEDIUM: "\n\n📊 市场存在一定不确定性，建议分批操作。",
            RiskLevel.LOW: "\n\n✅ 市场相对平稳，可按计划执行。",
        }
        
        factors_text = "\n\n**关键因素：**\n" + "\n".join([f"• {f}" for f in factors[:5]])
        
        disclaimer = "\n\n---\n*⚠️ 以上建议仅供参考，不构成投资依据。投资有风险，入市需谨慎。*"
        
        return base_advice + risk_advice.get(risk, "") + factors_text + disclaimer
    
    def _generate_llm_advice(
        self,
        price_info: Dict,
        sentiment: float,
        narrative: str,
        driver: str,
        signal: SignalType,
        risk: RiskLevel,
        factors: List[str],
    ) -> str:
        """使用 LLM 生成详细建议。"""
        logger.info("调用 LLM 生成投资建议...")
        
        # 构建提示词
        prompt = self._build_advice_prompt(
            price_info, sentiment, narrative, driver, signal, risk, factors
        )
        
        try:
            from openai import OpenAI
            
            # 选择 API
            if self.config.get("dashscope_api_key"):
                client = OpenAI(
                    api_key=self.config["dashscope_api_key"],
                    base_url=self.config["dashscope_base_url"],
                )
                model = self.config.get("dashscope_model", "qwen-max")
            elif self.config.get("openai_api_key"):
                client = OpenAI(
                    api_key=self.config["openai_api_key"],
                    base_url=self.config["openai_base_url"],
                )
                model = "gpt-3.5-turbo"
            else:
                logger.warning("未配置 LLM API，使用规则生成建议")
                return self._generate_rule_advice(signal, risk, factors)
            
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "你是一位专业的黄金市场分析师，擅长从多维度分析市场并给出投资建议。请用简洁专业的中文回答。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=800,
            )
            
            advice = response.choices[0].message.content
            logger.info("LLM 建议生成成功")
            
            # 添加免责声明
            disclaimer = "\n\n---\n*⚠️ 以上建议由 AI 生成，仅供参考，不构成投资依据。*"
            return advice + disclaimer
            
        except Exception as e:
            log_exception(logger, e, "LLM 调用失败")
            return self._generate_rule_advice(signal, risk, factors)
    
    def _build_advice_prompt(
        self,
        price_info: Dict,
        sentiment: float,
        narrative: str,
        driver: str,
        signal: SignalType,
        risk: RiskLevel,
        factors: List[str],
    ) -> str:
        """构建 LLM 提示词。"""
        # 价格信息
        price_text = "暂无数据"
        if price_info and price_info.get("gold"):
            g = price_info["gold"]
            price_text = f"Au(T+D): ¥{g.get('price', 'N/A')} (涨跌: {g.get('change', 0):+.2f}%)"
        
        factors_text = "\n".join([f"- {f}" for f in factors]) if factors else "无"
        
        return f"""请根据以下市场数据，为投资者提供黄金投资建议：

## 当前市场状况

**价格数据：**
{price_text}

**市场情绪：** {sentiment}/10

**主导叙事：** {narrative}

**核心驱动因素：** {driver}

**系统信号：** {signal.value}

**风险等级：** {risk.value}

**关键因素：**
{factors_text}

## 请提供：

1. **市场解读**（2-3句话概括当前市场状态）
2. **操作建议**（具体的买入/卖出/持有建议）
3. **风险提示**（需要注意的风险点）
4. **关键价位**（如果可能，给出支撑位和阻力位的参考）

请用专业但易懂的语言回答，控制在 300 字以内。"""


def create_advisor(use_llm: bool = None) -> MarketAdvisor:
    """
    创建市场顾问实例。
    
    Args:
        use_llm: 是否使用 LLM，None 表示从配置读取
    
    Returns:
        MarketAdvisor: 顾问实例
    """
    if use_llm is None:
        config = load_env()
        use_llm = os.getenv("ENABLE_ADVISOR", "true").lower() == "true"
        use_llm = use_llm and not config.get("use_mock_llm", True)
    
    return MarketAdvisor(use_llm=use_llm)


# ============ 模块测试 ============
if __name__ == "__main__":
    print("=== advisor.py 模块测试 ===\n")
    
    # 创建顾问
    advisor = create_advisor(use_llm=True)
    
    # 模拟数据
    mock_price_info = {
        "gold": {"name": "Au(T+D)", "price": 525.60, "change": 0.85},
        "silver": {"name": "Ag(T+D)", "price": 6.92, "change": 0.42},
    }
    
    mock_news_list = ["模拟新闻1", "模拟新闻2"]
    
    import networkx as nx
    mock_graph = nx.DiGraph()
    mock_graph.add_edge("避险需求", "金价", relation="支撑")
    
    # 执行分析
    print("📊 执行市场分析...")
    analysis = advisor.analyze(
        price_info=mock_price_info,
        news_list=mock_news_list,
        graph=mock_graph,
        sentiment_score=7.2,
        dominant_narrative="🌍 地缘政治",
        dominant_driver="避险需求",
        volatility=1.5,
    )
    
    # 输出结果
    print("\n" + "=" * 50)
    print(f"🕐 分析时间: {analysis.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📡 交易信号: {analysis.signal.value}")
    print(f"⚠️ 风险等级: {analysis.risk_level.value}")
    print(f"📈 置信度: {analysis.confidence}%")
    print(f"💰 建议仓位: {analysis.position_suggestion}")
    print(f"\n📝 摘要: {analysis.summary}")
    print("\n" + "=" * 50)
    print("📋 详细建议:")
    print(analysis.detailed_advice)
