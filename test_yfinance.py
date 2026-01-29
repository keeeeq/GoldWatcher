from data_loader import fetch_gold_price_yfinance

print("Testing Yahoo Finance Fetcher for Gold (GC=F)...")
result = fetch_gold_price_yfinance()

if result:
    print("✅ Success!")
    print(result)
else:
    print("❌ Failed.")
