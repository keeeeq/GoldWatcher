"""
data_sources_check.py - 数据源健康检查脚本

功能：
1. 检查所有数据源可用性
2. 验证返回数据的准确性
3. 生成数据源健康报告
4. 可用于定时监控

使用方法：
    python data_sources_check.py
"""

import sys
from datetime import datetime
from typing import Dict, List, Tuple
import warnings

warnings.filterwarnings("ignore")

# 添加当前目录到路径
sys.path.insert(0, ".")

from logger import get_logger

logger = get_logger("data_check")


def check_akshare_gold():
    """检查 AkShare 金价数据源。"""
    print("\n━━━ 检查 AkShare Au(T+D) ━━━")
    
    try:
        import akshare as ak
        
        df = ak.spot_hist_sge(symbol="Au(T+D)")
        
        if df is not None and not df.empty:
            latest = df.iloc[-1]
            price = float(latest["close"])
            date = str(latest["date"])
            
            print(f"✅ 状态: 正常")
            print(f"   最新价格: ¥{price:.2f}/克")
            print(f"   数据日期: {date}")
            print(f"   数据条数: {len(df)}")
            
            # 验证价格合理性
            if 800 <= price <= 1500:
                print(f"   价格校验: ✅ 合理")
                return True, price, date
            else:
                print(f"   价格校验: ⚠️ 可能异常 (当前范围预期: 800-1500)")
                return True, price, date
        else:
            print("❌ 状态: 返回空数据")
            return False, 0, ""
            
    except Exception as e:
        print(f"❌ 状态: 失败 - {e}")
        return False, 0, ""


def check_akshare_silver():
    """检查 AkShare 银价数据源。"""
    print("\n━━━ 检查 AkShare Ag(T+D) ━━━")
    
    try:
        import akshare as ak
        
        df = ak.spot_hist_sge(symbol="Ag(T+D)")
        
        if df is not None and not df.empty:
            latest = df.iloc[-1]
            price = float(latest["close"])
            date = str(latest["date"])
            
            print(f"✅ 状态: 正常")
            print(f"   最新价格: ¥{price:.2f}/克")
            print(f"   数据日期: {date}")
            return True, price, date
        else:
            print("❌ 状态: 返回空数据")
            return False, 0, ""
            
    except Exception as e:
        print(f"❌ 状态: 失败 - {e}")
        return False, 0, ""


def check_akshare_news():
    """检查 AkShare 新闻数据源。"""
    print("\n━━━ 检查 AkShare 东方财富新闻 ━━━")
    
    try:
        import akshare as ak
        
        df = ak.stock_news_em(symbol="黄金")
        
        if df is not None and not df.empty:
            count = len(df)
            sample = df.iloc[0]["新闻标题"] if "新闻标题" in df.columns else "N/A"
            
            print(f"✅ 状态: 正常")
            print(f"   新闻条数: {count}")
            print(f"   最新标题: {sample[:50]}...")
            return True, count
        else:
            print("❌ 状态: 返回空数据")
            return False, 0
            
    except Exception as e:
        print(f"❌ 状态: 失败 - {e}")
        return False, 0


def check_sina_gold():
    """检查新浪财经黄金 ETF 数据。"""
    print("\n━━━ 检查新浪财经黄金ETF ━━━")
    
    try:
        import requests
        
        url = "https://hq.sinajs.cn/list=sh518880"
        headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}
        
        response = requests.get(url, headers=headers, timeout=10)
        response.encoding = "gbk"
        
        if response.status_code == 200 and "=" in response.text:
            data = response.text.split("=")[1].strip('";\n')
            parts = data.split(",")
            
            if len(parts) >= 4:
                name = parts[0]
                price = float(parts[3])
                estimated_gold = price * 100
                
                print(f"✅ 状态: 正常")
                print(f"   ETF名称: {name}")
                print(f"   ETF价格: ¥{price:.3f}")
                print(f"   估算金价: ¥{estimated_gold:.2f}/克 (仅供参考)")
                return True, price
        
        print("❌ 状态: 解析失败")
        return False, 0
        
    except Exception as e:
        print(f"❌ 状态: 失败 - {e}")
        return False, 0


def check_international_gold():
    """检查国际金价数据。"""
    print("\n━━━ 检查国际金价 (伦敦金) ━━━")
    
    try:
        import akshare as ak
        
        df = ak.futures_foreign_commodity_realtime(symbol="伦敦金")
        
        if df is not None and not df.empty:
            row = df.iloc[0]
            price = float(row.get("最新价", 0))
            
            if price > 0:
                estimated_cny = price * 7.2 / 31.1035
                
                print(f"✅ 状态: 正常")
                print(f"   伦敦金: ${price:.2f}/盎司")
                print(f"   换算人民币: ¥{estimated_cny:.2f}/克 (按汇率7.2)")
                return True, price
        
        print("⚠️ 状态: 数据异常")
        return False, 0
        
    except Exception as e:
        print(f"❌ 状态: 失败 - {e}")
        return False, 0


def generate_report(results: Dict) -> str:
    """生成数据源健康报告。"""
    report = []
    report.append("\n" + "=" * 60)
    report.append("📊 数据源健康报告")
    report.append(f"   检查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("=" * 60)
    
    # 统计
    total = len(results)
    success = sum(1 for v in results.values() if v[0])
    
    report.append(f"\n📈 总体状态: {success}/{total} 数据源可用")
    
    if success == total:
        report.append("✅ 所有数据源正常！")
    elif success >= total // 2:
        report.append("⚠️ 部分数据源异常，但核心功能可用")
    else:
        report.append("❌ 多数数据源异常，需要检查！")
    
    # 详细状态
    report.append("\n📋 详细状态:")
    for name, (status, *details) in results.items():
        status_icon = "✅" if status else "❌"
        report.append(f"   {status_icon} {name}")
    
    # 建议
    if not results.get("AkShare Au(T+D)", [False])[0]:
        report.append("\n⚠️ 建议: AkShare 金价失败，请检查网络或更新 akshare")
    
    if not results.get("东方财富新闻", [False])[0]:
        report.append("\n⚠️ 建议: 新闻源失败，将使用模拟数据")
    
    report.append("\n" + "=" * 60)
    
    return "\n".join(report)


def main():
    """主函数：执行所有数据源检查。"""
    print("=" * 60)
    print("🔍 GoldWatcher 数据源健康检查")
    print(f"   检查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    results = {}
    
    # 检查各数据源
    results["AkShare Au(T+D)"] = check_akshare_gold()
    results["AkShare Ag(T+D)"] = check_akshare_silver()
    results["东方财富新闻"] = check_akshare_news()
    results["新浪财经ETF"] = check_sina_gold()
    results["国际金价"] = check_international_gold()
    
    # 生成报告
    report = generate_report(results)
    print(report)
    
    # 保存报告到日志
    logger.info("数据源健康检查完成")
    for name, (status, *_) in results.items():
        logger.info(f"  {name}: {'正常' if status else '异常'}")
    
    return results


if __name__ == "__main__":
    main()
