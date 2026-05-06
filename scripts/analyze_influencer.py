# -*- coding: utf-8 -*-
"""
大 V 情报追踪系统 - 并发加速版 (带断点续传)
职责：
1. 并发 LLM 信号提取 (充分利用 40RPM 限制)
2. 增量回测与数据抓取
3. 线程安全的断点存档
"""

import json
import logging
import os
import re
import sys
import time
import threading
from datetime import datetime, date, timedelta
from typing import Any, Dict, List, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

# 确保可以导入项目模块
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import litellm
from src.config import get_config
from src.core.backtest_engine import BacktestEngine, EvaluationConfig
from src.services.name_to_code_resolver import resolve_name_to_code
from data_provider.base import DataFetcherManager

# 初始化日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# ==============================================================================
# Helper & Config
# ==============================================================================
class SimpleBar:
    def __init__(self, dt, high, low, close):
        self.date = dt
        self.high = high
        self.low = low
        self.close = close

EXTRACTION_PROMPT = """你是一个顶级的金融情报分析专家。请分析以下推文内容，识别出其中的投资观点。
输出格式：必须返回一个 JSON 数组，数组中每个对象包含：
- tweet_id: 对应的推文 ID (必须从输入中提取 [ID:xxx] 中的 xxx)
- stock_name: 标的名称
- advice: buy/sell/hold/wait
- confidence: 1-10
- logic: 投资逻辑摘要
- signal_type: explicit_call 或 sector_bull

若无信号返回 []。仅返回 JSON 且不要包含任何解释。"""

# ==============================================================================
# 核心类定义
# ==============================================================================

class InfluencerAnalyzer:
    def __init__(self, influencer_id: str, max_workers: int = 5):
        self.influencer_id = influencer_id
        self.max_workers = max_workers
        self.config = get_config()
        self.engine = BacktestEngine()
        self.fetcher = DataFetcherManager()
        self.model = self.config.litellm_model
        
        self.cache_dir = "./data/influencer_cache"
        os.makedirs(self.cache_dir, exist_ok=True)
        self.cache_file = os.path.join(self.cache_dir, f"signals_{influencer_id}.json")
        
        self.lock = threading.Lock()
        self.processed_data = self._load_cache()
        self.benchmark_data_cache = {} # 新增基准数据缓存
        self.stats = {"total": 0, "new": 0, "signals": 0, "backtests": 0}

    def _load_cache(self) -> Dict[str, Any]:
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def _save_cache(self):
        def json_serial(obj):
            if isinstance(obj, (datetime, date)):
                return obj.isoformat()
            raise TypeError("Type %s not serializable" % type(obj))

        with self.lock:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.processed_data, f, ensure_ascii=False, indent=2, default=json_serial)

    def load_tweets(self, file_path: str, limit: int = 0) -> List[Dict[str, Any]]:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        def parse_dt(s):
            try: return datetime.strptime(s, "%Y-%m-%d %H:%M:%S %z")
            except: return datetime.min.replace(tzinfo=None)
        
        # 按时间从旧到新排序
        tweets = sorted(data, key=lambda x: parse_dt(x.get("created_at", "")))
        if limit > 0:
            # 取最早的 limit 条，确保有足够的后续数据进行 20 日回测
            tweets = tweets[:limit]
            
        self.stats["total"] = len(tweets)
        return tweets

    def _process_batch(self, batch: List[Dict[str, Any]], batch_idx: int, total_batches: int):
        """单个批次的处理逻辑（线程执行）"""
        batch_text = "\n---\n".join([f"[ID:{t.get('id')}] [Date:{t['created_at']}] {t['full_text']}" for t in batch])
        
        try:
            # 记录请求开始时间，用于观察频率
            logger.info(f"发送批次 {batch_idx}/{total_batches} 到 LLM...")
            
            response = litellm.completion(
                model=self.model,
                messages=[{"role": "system", "content": EXTRACTION_PROMPT}, {"role": "user", "content": batch_text}],
                temperature=0.1, timeout=300
            )
            res = response.choices[0].message.content.strip()
            clean_json = re.sub(r'```json|```', '', res).strip()
            batch_signals = json.loads(clean_json)
            
            with self.lock:
                # 预创建记录
                for t in batch:
                    tid_str = str(t.get("id"))
                    self.processed_data[tid_str] = {
                        "date": t.get("created_at"),
                        "text": t.get("full_text"),
                        "signals": []
                    }
                # 填充信号
                if isinstance(batch_signals, list):
                    for s in batch_signals:
                        tid = str(s.get("tweet_id"))
                        if tid in self.processed_data:
                            self.processed_data[tid]["signals"].append(s)
            
            self._save_cache()
            logger.info(f"批次 {batch_idx} 完成并保存。")
            
        except Exception as e:
            logger.error(f"批次 {batch_idx} 失败: {e}")

    def extract_signals_parallel(self, tweets: List[Dict[str, Any]]):
        """并发提取信号"""
        to_process = [t for t in tweets if str(t.get("id")) not in self.processed_data]
        self.stats["new"] = len(to_process)
        
        if not to_process:
            logger.info("所有推文均已缓存。")
            return

        batch_size = 5
        batches = [to_process[i:i + batch_size] for i in range(0, len(to_process), batch_size)]
        
        logger.info(f"启动并发提取：{len(to_process)} 条推文，{len(batches)} 个批次，并发数={self.max_workers}")
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = []
            for idx, batch in enumerate(batches):
                # 稍微错开启动时间，避免瞬间突发请求
                time.sleep(0.8) 
                futures.append(executor.submit(self._process_batch, batch, idx + 1, len(batches)))
            
            for future in as_completed(futures):
                future.result()

    def _process_single_backtest(self, tid, data, s):
        # 忽略 A 股 (6位数字代码)
        code = s.get("actual_code", s.get("stock_name", "")).strip().upper()
        if any(c.isdigit() for c in code) and len(code) == 6:
            logger.info(f"  [跳过] A 股标的: {code}")
            return
        
        tweet_date = data.get("date", "")
        name = s.get("stock_name", "")
        TICKER_FIXES = {"NVIDIA": "NVDA", "NVIDI": "NVDA", "GOOGLE": "GOOGL", "GOOL": "GOOGL", "MICROSOFT": "MSFT", "XIAOPENG": "XPEV"}
        SECTOR_KEYWORDS = ["板块", "行业", "公司", "芯片", "半导体", "电力"]
        
        # 1. 解析代码
        code = TICKER_FIXES.get(name.upper())
        if not code:
            ticker_match = re.search(r'[\$\(]([A-Z]{1,5})[\)\b]', name)
            if ticker_match: code = ticker_match.group(1)
        if not code and any(kw in name for kw in SECTOR_KEYWORDS):
            return
        if not code:
            code = resolve_name_to_code(name)
        if not code:
            return

        try:
            dt_match = re.search(r'(\d{4}-\d{2}-\d{2})', tweet_date)
            if not dt_match: return
            analysis_date = datetime.strptime(dt_match.group(1), "%Y-%m-%d").date()

            # 拉取 60 交易日（约 90 自然日）数据
            df, _ = self.fetcher.get_daily_data(
                stock_code=code,
                start_date=analysis_date.strftime("%Y-%m-%d"),
                end_date=(analysis_date + timedelta(days=90)).strftime("%Y-%m-%d")
            )
            if df is None or df.empty: return
            
            df['date_obj'] = df.index.date if hasattr(df.index, 'date') else df['date'].dt.date
            valid_bars = df[df['date_obj'] >= analysis_date]
            if valid_bars.empty: return
            
            start_bar = valid_bars.iloc[0]
            start_price = float(start_bar['close'])
            
            # 多时间窗口评估
            windows = [5, 20, 60]
            eval_results = {}
            max_drawdown = 0.0
            
            # 提前准备好长窗口数据
            forward_df = df[df['date_obj'] > start_bar['date_obj']].head(60)
            if forward_df.empty: return
            
            # 计算期间最大回撤 (基于最低价)
            lowest_price = forward_df['low'].min()
            if lowest_price < start_price:
                max_drawdown = (lowest_price - start_price) / start_price * 100

            # 统一使用 QQQ 作为基准
            benchmark_code = "QQQ"
            
            # 获取基准数据 (带缓存)
            cache_key = f"{benchmark_code}_{analysis_date.strftime('%Y-%m-%d')}"
            with self.lock:
                benchmark_returns = self.benchmark_data_cache.get(cache_key)

            if benchmark_returns is None:
                b_df, _ = self.fetcher.get_daily_data(
                    stock_code=benchmark_code,
                    start_date=analysis_date.strftime("%Y-%m-%d"),
                    end_date=(analysis_date + timedelta(days=90)).strftime("%Y-%m-%d")
                )
                benchmark_returns = {}
                if b_df is not None and not b_df.empty:
                    b_df['date_obj'] = b_df.index.date if hasattr(b_df.index, 'date') else b_df['date'].dt.date
                    b_valid = b_df[b_df['date_obj'] >= analysis_date]
                    if not b_valid.empty:
                        b_start = float(b_valid.iloc[0]['close'])
                        for w in [5, 20, 60]:
                            b_fwd = b_df[b_df['date_obj'] > b_valid.iloc[0]['date_obj']].head(w)
                            if not b_fwd.empty:
                                benchmark_returns[f"{w}d"] = (float(b_fwd.iloc[-1]['close']) - b_start) / b_start * 100
                with self.lock:
                    self.benchmark_data_cache[cache_key] = benchmark_returns

            for w in windows:
                w_df = forward_df.head(w)
                if len(w_df) < w * 0.7: continue # 数据不足
                
                forward_bars = [SimpleBar(row['date_obj'], row['high'], row['low'], row['close']) for _, row in w_df.iterrows()]
                eval_config = EvaluationConfig(eval_window_days=w)
                
                bt_res = self.engine.evaluate_single(
                    operation_advice=s.get("advice", "buy"),
                    analysis_date=start_bar['date_obj'],
                    start_price=start_price,
                    forward_bars=forward_bars,
                    stop_loss=None, take_profit=None, config=eval_config
                )
                if bt_res and bt_res.get("eval_status") == "completed":
                    # 计算 Alpha
                    stock_ret = bt_res.get("stock_return_pct", 0)
                    b_ret = benchmark_returns.get(f"{w}d", 0)
                    bt_res["alpha"] = stock_ret - b_ret
                    eval_results[f"{w}d"] = bt_res

            if eval_results:
                s["multi_backtests"] = eval_results
                s["max_drawdown_60d"] = max_drawdown
                s["actual_code"] = code
                with self.lock:
                    self.stats["backtests"] += 1
                self._save_cache()
                logger.info(f"  [完成] {code} 回测: 20d={eval_results.get('20d', {}).get('stock_return_pct', 0):.2f}% MDD={max_drawdown:.2f}%")
        except Exception as e:
            logger.error(f"  [异常] 处理 {code} 失败: {e}")

    def run_backtests_incremental(self):
        """增量多窗口回测 (并发)"""
        logger.info("开始增量多窗口回测评估...")
        
        pending_signals = []
        for tid, data in self.processed_data.items():
            for s in data["signals"]:
                if "multi_backtests" not in s and (s.get("confidence") or 0) >= 7:
                    pending_signals.append((tid, data["date"], s))

        if not pending_signals:
            logger.info("没有需要回测的新信号。")
            return

        logger.info(f"待回测信号数量: {len(pending_signals)}，启动并发评估...")
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = [executor.submit(self._process_single_backtest, tid, d, s) for tid, d, s in pending_signals]
            for future in as_completed(futures):
                future.result()

    def generate_report(self) -> str:
        all_results = []
        seen_signals = set() # (normalized_code, date, advice)
        
        for tid, data in self.processed_data.items():
            t_date = data.get("date", "")[:10]
            for s in data["signals"]:
                if "multi_backtests" in s:
                    # 关键优化：优先使用标准化代码，并统一转大写
                    code = s.get("actual_code", s.get("stock_name", "")).strip().upper()
                    advice = s.get("advice", "buy").strip().lower()
                    
                    # 组合键去重
                    unique_key = (code, t_date, advice)
                    if unique_key in seen_signals:
                        continue
                        
                    seen_signals.add(unique_key)
                    
                    # 忽略 A 股 (6位数字代码)
                    if any(c.isdigit() for c in code) and len(code) == 6:
                        continue

                    display_name = code if code else s.get("stock_name", "")
                    s["display_name"] = display_name
                    s["tweet_date"] = t_date
                    all_results.append(s)

        report = [f"# 大 V 战绩核验报告 (专业多窗口版)", f"\n## 1. 统计"]
        report.append(f"- 累计去重信号: {len(all_results)} 个")
        
        if all_results:
            rois_20d = [r["multi_backtests"].get("20d", {}).get("stock_return_pct", 0) for r in all_results if "20d" in r["multi_backtests"]]
            if rois_20d:
                avg_roi = sum(rois_20d) / len(rois_20d)
                wins = [r for r in rois_20d if r > 0]
                losses = [r for r in rois_20d if r <= 0]
                win_rate = len(wins) / len(rois_20d) * 100
                
                # 计算盈亏比
                avg_win = sum(wins)/len(wins) if wins else 0
                avg_loss = abs(sum(losses)/len(losses)) if losses else 1
                pl_ratio = avg_win / avg_loss if avg_loss > 0 else 0
                
                report.append(f"- **平均 20 日收益: {avg_roi:.2f}%**")
                report.append(f"- **20 日胜率: {win_rate:.1f}%**")
                report.append(f"- **盈亏比: {pl_ratio:.2f}** (胜均赚 {avg_win:.1f}% / 败均亏 {avg_loss:.1f}%)")
                
                # 最大盈亏项
                best_trade = max(all_results, key=lambda x: x["multi_backtests"].get("20d", {}).get("stock_return_pct", -999))
                worst_trade = min(all_results, key=lambda x: x["multi_backtests"].get("20d", {}).get("stock_return_pct", 999))
                report.append(f"- **最大单笔盈利: {best_trade['display_name']} ({best_trade['multi_backtests']['20d']['stock_return_pct']:.1f}%)**")
                report.append(f"- **最大单笔亏损: {worst_trade['display_name']} ({worst_trade['multi_backtests']['20d']['stock_return_pct']:.1f}%)**")

        # 集中度分析
        from collections import Counter
        ticker_counts = Counter([r['display_name'] for r in all_results]).most_common(5)
        report.append(f"- **关注度最高标的**: {', '.join([f'{name}({count}次)' for name, count in ticker_counts])}")

        report.append(f"\n## 2. 战绩详情 (Top 50)")
        report.append("| 标的 | 建议 | 信号日期 | 5日收益 | 20日收益 | Alpha(20d) | 最大回撤(60d) |")
        report.append("| --- | --- | --- | --- | --- | --- | --- |")
        
        sorted_results = sorted(all_results, key=lambda x: x.get('tweet_date', ''), reverse=True)[:50]
        for r in sorted_results:
            b_5 = r["multi_backtests"].get("5d", {}).get("stock_return_pct", 0)
            b_20 = r["multi_backtests"].get("20d", {}).get("stock_return_pct", 0)
            alpha_20 = r["multi_backtests"].get("20d", {}).get("alpha", 0)
            b_60 = r["multi_backtests"].get("60d", {}).get("stock_return_pct", 0)
            mdd = r.get("max_drawdown_60d", 0.0)
            
            def fmt(val): return f"{val:.2f}%" if val else "-"
            
            report.append(f"| **{r['display_name']}** | {r['advice']} | {r.get('tweet_date', '')[:10]} | {fmt(b_5)} | {fmt(b_20)} | {fmt(alpha_20)} | {mdd:.2f}% |")
        
        return "\n".join(report)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True)
    parser.add_argument("--id", default="trumoo")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()

    analyzer = InfluencerAnalyzer(args.id, max_workers=args.workers)
    tweets = analyzer.load_tweets(args.file, limit=args.limit)
    
    analyzer.extract_signals_parallel(tweets)
    analyzer.run_backtests_incremental()
    
    report = analyzer.generate_report()
    with open(f"report_{args.id}.md", "w", encoding="utf-8") as f:
        f.write(report)
    logger.info(f"分析完成！报告：report_{args.id}.md")
