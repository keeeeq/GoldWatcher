import requests
import xml.etree.ElementTree as ET

def test_rss(url, name):
    print(f"\nTesting {name} ({url})...")
    try:
        resp = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            print(f"Content Start: {resp.text[:100]}...")
            # 简单尝试解析
            try:
                root = ET.fromstring(resp.content)
                items = root.findall(".//item")
                print(f"✅ Parsed {len(items)} items.")
                if items:
                    print(f"Sample: {items[0].find('title').text}")
            except Exception as e:
                print(f"⚠️ XML Parsing Error: {e}")
        else:
            print("❌ Request failed.")
    except Exception as e:
        print(f"❌ Error: {e}")

# 新浪财经要闻
test_rss("http://rss.sina.com.cn/roll/news/finance/c/zs.xml", "Sina Finance")

# 联合早报财经 (通常比较稳定)
test_rss("https://www.zaobao.com.sg/rss/finance", "Zaobao Finance")

# 华尔街见闻 (可能没有官方 RSS，尝试第三方 hub 格式)
# 尝试直接访问 API
test_rss("https://api-one-wscn.awtmt.com/v1/news/global", "WallStreetCN API (Not RSS)")

# 搜狐财经
test_rss("http://rss.news.sohu.com/finance.xml", "Sohu Finance")
