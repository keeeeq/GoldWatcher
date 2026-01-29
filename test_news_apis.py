import akshare as ak
import pandas as pd
from datetime import datetime

def test_interface(name, func, **kwargs):
    print(f"\nTesting {name}...")
    try:
        df = func(**kwargs)
        if df is not None and not df.empty:
            print(f"✅ Success! Got {len(df)} items.")
            print(df.head(1).to_string())
            return True
        else:
            print("❌ Empty result.")
            return False
    except Exception as e:
        print(f"❌ Failed: {e}")
        return False

print("Scanning akshare for news interfaces...")
all_funcs = dir(ak)
candidates = [f for f in all_funcs if 'news' in f or 'telegraph' in f or 'js' in f]

# 过滤掉显然无关的
candidates = [f for f in candidates if 'stock' in f or 'futures' in f or 'bond' not in f and 'fund' not in f]

print(f"Found {len(candidates)} candidates.")

# 针对性测试几个 promising 的接口

# 1. 财联社电报
if 'stock_telegraph_cls' in all_funcs:
    test_interface("stock_telegraph_cls", ak.stock_telegraph_cls)

# 2. 金十数据
# 查找金十相关
js_funcs = [f for f in all_funcs if 'js' in f and 'news' in f]
print(f"Jinshi funcs: {js_funcs}")
for f in js_funcs:
    test_interface(f, getattr(ak, f))
    
# 3. 新浪财经
# 查找新浪相关
sina_funcs = [f for f in all_funcs if 'sina' in f and 'news' in f]
print(f"Sina funcs: {sina_funcs}")

# 4. 东方财富全球
if 'stock_news_em' in all_funcs:
    # 尝试不同参数获取宏观新闻
    # 默认 symbol="黄金" 可能只返回个股
    # 尝试 symbol="宏观" 或其他代码?
    pass

# 5. 期货新闻 (通常包含贵金属)
if 'futures_news_shfe' in all_funcs: # 上期所
    test_interface("futures_news_shfe", ak.futures_news_shfe, symbol="贵金属")
    
# 6. 华尔街见闻
wallstreet_funcs = [f for f in all_funcs if 'wallstreet' in f]
print(f"Wallstreet funcs: {wallstreet_funcs}")
