# 🏆 GoldWatcher Pro v2.1

> **情绪驱动型黄金市场监控仪表盘** —— 真实数据 · AI 分析 · 投资建议 · 知识图谱

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://goldwatcher.streamlit.app)

---

## ✨ 核心特色 (v2.1 全新升级)

- **💯 百条级感知**：每次刷新处理 **100条** 真实市场新闻（覆盖东方财富/新浪/财联社）。
- **🧠 时序知识图谱**：基于**时间衰减算法** ($Weight = e^{-0.1 \Delta t}$) ，精准捕捉最新的市场主导因素。
- **📊 100% 真实数据**：彻底移除模拟逻辑，所有分析基于真实信息。
- **🤖 智能投资建议**：综合价格、情绪、叙事三维度生成 AI 建议。

---

## 🚀 部署指南

本项目支持一键部署到 Streamlit Community Cloud。

### [👉 点击查看详细部署文档 (DEPLOY.md)](DEPLOY.md)

1. Fork 本仓库到你的 GitHub。
2. 在 [Streamlit Cloud](https://share.streamlit.io/) 导入仓库。
3. 在 Secrets 中配置 API Key：
   ```toml
   DASHSCOPE_API_KEY = "sk-..."
   USE_MOCK_LLM = "false"
   ```

---

## 📊 数据来源

> ⚠️ **所有页面数据均为真实数据**

| 数据类型 | 来源 | API | 真实性 |
|---------|------|-----|-------|
| **Au(T+D) 金价** | 上海黄金交易所 | AkShare `spot_hist_sge` | ✅ 100% 真实 |
| **财经新闻** | 东方财富 | AkShare `stock_news_em` | ✅ 100% 真实 |
| **三元组提取** | 通义千问 | 阿里云百炼 API | 🤖 AI 生成 |
| **图谱权重** | 时间衰减算法 | Newton's Law of Cooling | ⚡ 实时计算 |

---

## 🛠️ 技术架构

```
┌─────────────────────────────────────────────────────────┐
│                    GoldWatcher Pro                       │
├─────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │
│  │ data_loader │  │ news_agent  │  │  advisor    │     │
│  │  金价获取    │  │  100条新闻   │  │  AI建议     │     │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘     │
│         │                │                │             │
│  ┌──────▼────────────────▼────────────────▼──────┐     │
│  │           knowledge_engine                     │     │
│  │           时序知识图谱 (Time Decay)             │     │
│  └───────────────────────┬───────────────────────┘     │
│                          │                              │
│  ┌───────────────────────▼───────────────────────┐     │
│  │               app.py (Streamlit)               │     │
│  │               Dashboard 可视化                  │     │
│  └─────────────────────────────────────────────────┘     │
└─────────────────────────────────────────────────────────┘
```

---

## 📁 项目结构

```
GoldWatcher/
├── app.py                  # 主仪表盘入口
├── data_loader.py          # 金融数据获取
├── news_agent.py           # 新闻爬虫 (100条/次)
├── knowledge_engine.py     # 时序知识图谱引擎
├── advisor.py              # AI 投资建议模块
├── logger.py               # 统一日志系统
├── utils.py                # 工具函数
├── data_sources_check.py   # 健康检查
├── logs/                   # 日志
├── data/                   # 本地缓存 (SQLite)
├── requirements.txt        # 依赖包
├── DEPLOY.md               # 部署文档
└── README.md               # 项目说明
```

---

## 📝 更新日志

### v2.1 (2026-01-29) - Current
- ✅ **大规模数据**：新闻采集量扩容至 100 条。
- ✅ **时序权重**：引入指数衰减算法优化 PageRank。
- ✅ **真实性强化**：彻底移除模拟数据回退逻辑。
- ✅ **部署准备**：生成 Dockerfile 与 DEPLOY.md。

### v2.0 (2026-01-29)
- ✅ 修复金价数据错误。
- ✅ 添加 SQLite 缓存与持久化。
- ✅ 优化知识图谱 Prompt。

---

## 📜 License

MIT License
