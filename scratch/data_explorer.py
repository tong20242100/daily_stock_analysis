# -*- coding: utf-8 -*-
import json
import os

file_path = "/Users/tong/daily_stock_analysis/twitter-UserTweets-1778042993693.json"
with open(file_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

print(f"Total items in JSON: {len(data)}")
print("-" * 80)

# 打印前 50 条推文的简化视图
for i, t in enumerate(data[:50]):
    created_at = t.get("created_at", "N/A")
    full_text = t.get("full_text", "").replace("\n", " ")
    media_count = len(t.get("media", []))
    favs = t.get("favorite_count", 0)
    
    # 简单的“推票”识别逻辑：包含 $ 符号或者特定长度
    is_pick = "$" in full_text or any(kw in full_text for kw in ["买", "卖", "仓", "新高", "跌", "涨"])
    pick_tag = "[SIGNAL?]" if is_pick else "[CHAT]"
    
    print(f"{i+1:02d}. [{created_at}] {pick_tag} (Media:{media_count}, Fav:{favs})")
    print(f"    {full_text[:120]}...")
    print("-" * 80)
