"""
从源头出发：彻底理解大 V 帖子的数据结构。
不做任何假设，直接看数据说话。
"""
import json
import sys
from collections import Counter
from datetime import datetime

file_path = "/Users/tong/daily_stock_analysis/twitter-UserTweets-1778042993693.json"

with open(file_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

# ============ 1. 顶层结构 ============
print("=" * 60)
print("1. 顶层结构")
print("=" * 60)
print(f"   类型: {type(data).__name__}")
if isinstance(data, list):
    print(f"   长度: {len(data)}")
    if data:
        print(f"   第一个元素类型: {type(data[0]).__name__}")
elif isinstance(data, dict):
    print(f"   顶层 keys: {list(data.keys())}")

# ============ 2. 单条推文的完整字段 ============
print("\n" + "=" * 60)
print("2. 单条推文所有字段（第一条）")
print("=" * 60)

def show_structure(obj, prefix="", depth=0):
    """递归展示数据结构，只展示2层"""
    if depth > 2:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, dict):
                print(f"   {prefix}{k}: {{dict, {len(v)} keys}}")
                show_structure(v, prefix=prefix + "  ", depth=depth+1)
            elif isinstance(v, list):
                print(f"   {prefix}{k}: [list, {len(v)} items]")
                if v and depth < 2:
                    show_structure(v[0], prefix=prefix + "  ", depth=depth+1)
            else:
                val_str = str(v)[:80] if v else "null"
                print(f"   {prefix}{k}: {type(v).__name__} = {val_str}")

first = data[0] if isinstance(data, list) else list(data.values())[0]
show_structure(first)

# ============ 3. 日期范围与分布 ============
print("\n" + "=" * 60)
print("3. 日期范围与时间分布")
print("=" * 60)

dates = []
date_formats_found = Counter()
for item in (data if isinstance(data, list) else data.values()):
    raw = item.get("created_at", "")
    if raw:
        date_formats_found[raw[:3]] += 1  # 前3个字符判断格式
        dates.append(raw)

if dates:
    print(f"   总条数: {len(dates)}")
    dates_sorted = sorted(dates)
    print(f"   最早: {dates_sorted[0]}")
    print(f"   最晚: {dates_sorted[-1]}")
    print(f"   日期格式前缀分布: {dict(date_formats_found.most_common(5))}")

# ============ 4. 有图片的推文占比 ============
print("\n" + "=" * 60)
print("4. 媒体内容分析")
print("=" * 60)

has_media = 0
media_types = Counter()
has_urls = 0
has_quoted = 0
has_retweeted = 0

for item in (data if isinstance(data, list) else data.values()):
    # 图片/视频
    entities = item.get("entities", {}) or {}
    ext_entities = item.get("extended_entities", {}) or {}
    media_list = entities.get("media", []) or ext_entities.get("media", [])
    if media_list:
        has_media += 1
        for m in media_list:
            media_types[m.get("type", "unknown")] += 1
    
    # URLs
    urls = entities.get("urls", [])
    if urls:
        has_urls += 1
    
    # 引用/转推
    if item.get("quoted_status") or item.get("quoted_status_id"):
        has_quoted += 1
    if item.get("retweeted_status"):
        has_retweeted += 1

total = len(data) if isinstance(data, list) else len(data)
print(f"   含媒体(图片/视频): {has_media}/{total} ({has_media/total*100:.1f}%)")
print(f"   媒体类型分布: {dict(media_types)}")
print(f"   含外部链接: {has_urls}/{total}")
print(f"   引用推文: {has_quoted}/{total}")
print(f"   转推: {has_retweeted}/{total}")

# ============ 5. 文本内容特征 ============
print("\n" + "=" * 60)
print("5. 文本内容特征")
print("=" * 60)

import re
ticker_counter = Counter()
text_lengths = []
has_ticker = 0

for item in (data if isinstance(data, list) else data.values()):
    text = item.get("full_text", "")
    text_lengths.append(len(text))
    tickers = re.findall(r'\$([A-Z]{1,5})', text)
    if tickers:
        has_ticker += 1
        ticker_counter.update(tickers)

print(f"   含 $Ticker 的推文: {has_ticker}/{total} ({has_ticker/total*100:.1f}%)")
print(f"   文本平均长度: {sum(text_lengths)/len(text_lengths):.0f} 字符")
print(f"   文本最大长度: {max(text_lengths)} 字符")
print(f"   Top 15 Ticker 出现频率:")
for ticker, count in ticker_counter.most_common(15):
    print(f"      ${ticker}: {count} 次")

# ============ 6. 用户信息（大 V 画像） ============
print("\n" + "=" * 60)
print("6. 大 V 用户信息")
print("=" * 60)

user_info = first.get("user", {}) if isinstance(first, dict) else {}
if user_info:
    print(f"   用户名: {user_info.get('name')}")
    print(f"   Screen Name: @{user_info.get('screen_name')}")
    print(f"   粉丝数: {user_info.get('followers_count')}")
    print(f"   关注数: {user_info.get('friends_count')}")
    print(f"   推文数: {user_info.get('statuses_count')}")
    print(f"   简介: {user_info.get('description', '')[:100]}")
    print(f"   认证: {user_info.get('verified')}")

# ============ 7. 互动数据（衡量影响力） ============
print("\n" + "=" * 60)
print("7. 互动数据分布")
print("=" * 60)

fav_counts = []
retweet_counts = []
reply_counts = []
for item in (data if isinstance(data, list) else data.values()):
    fav_counts.append(item.get("favorite_count", 0) or 0)
    retweet_counts.append(item.get("retweet_count", 0) or 0)
    reply_counts.append(item.get("reply_count", 0) or 0)

print(f"   点赞: 平均={sum(fav_counts)/len(fav_counts):.0f}, 最高={max(fav_counts)}, 中位={sorted(fav_counts)[len(fav_counts)//2]}")
print(f"   转发: 平均={sum(retweet_counts)/len(retweet_counts):.0f}, 最高={max(retweet_counts)}, 中位={sorted(retweet_counts)[len(retweet_counts)//2]}")
print(f"   回复: 平均={sum(reply_counts)/len(reply_counts):.0f}, 最高={max(reply_counts)}, 中位={sorted(reply_counts)[len(reply_counts)//2]}")

# ============ 8. 重复内容检测 ============
print("\n" + "=" * 60)
print("8. 重复内容检测")
print("=" * 60)

texts = [item.get("full_text", "") for item in (data if isinstance(data, list) else data.values())]
unique_texts = set(texts)
print(f"   总推文: {len(texts)}")
print(f"   唯一文本: {len(unique_texts)}")
print(f"   重复率: {(1 - len(unique_texts)/len(texts))*100:.1f}%")

tweet_ids = [item.get("id_str") or str(item.get("id", "")) for item in (data if isinstance(data, list) else data.values())]
unique_ids = set(tweet_ids)
print(f"   唯一 ID: {len(unique_ids)}")
print(f"   ID 重复数: {len(tweet_ids) - len(unique_ids)}")
