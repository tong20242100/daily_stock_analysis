import json

def find_tweets(data):
    results = []
    if isinstance(data, list):
        for item in data:
            results.extend(find_tweets(item))
    elif isinstance(data, dict):
        if "full_text" in data and "150" in data["full_text"] and "美光" in data["full_text"]:
            results.append((data.get("created_at"), data["full_text"]))
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                results.extend(find_tweets(value))
    return results

file_path = "/Users/tong/daily_stock_analysis/twitter-UserTweets-1778042993693.json"
with open(file_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

found = find_tweets(data)
for date, text in found:
    print(f"Date: {date}\nText: {text}\n")
