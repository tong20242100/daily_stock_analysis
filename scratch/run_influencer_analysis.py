# -*- coding: utf-8 -*-
import json
import os
import sys
sys.path.append(os.getcwd())
from src.config import get_config
import litellm

def run_analysis():
    config = get_config()
    file_path = '/Users/tong/daily_stock_analysis/twitter-UserTweets-1778042993693.json'
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 抽取有实质内容的推文
    samples = [t for t in data if len(t.get('full_text', '')) > 40][:40]
    content = '\n'.join([f"[{t.get('created_at')}] {t.get('full_text')}" for t in samples])

    prompt = """
你是一个专业的投资研究分析师。请分析以下推文，整理出博主的核心投资标的及其操作脉络。
输出要求：
1. 识别核心标的（股票、ETF）。
2. 梳理时间线上的动作（建仓、加仓、持有、减仓、清仓）。
3. 提取核心逻辑。

输出格式：Markdown。
"""

    print("Sending request to LLM...")
    try:
        resp = litellm.completion(
            model=config.litellm_model or 'gemini/gemini-2.0-flash',
            messages=[{'role': 'user', 'content': prompt + '\n' + content}]
        )
        result = resp.choices[0].message.content
        with open("influencer_history_summary.md", "w", encoding="utf-8") as f:
            f.write(result)
        print("Analysis completed. Result saved to influencer_history_summary.md")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    run_analysis()
