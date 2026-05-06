import sys
import os
from datetime import date
from collections import namedtuple

# 确保能导入 src
sys.path.append(os.getcwd())

from src.core.backtest_engine import BacktestEngine
from collections import namedtuple

BacktestConfig = namedtuple('BacktestConfig', ['eval_days', 'engine_version', 'neutral_band_pct'])

SimpleBar = namedtuple('SimpleBar', ['date_obj', 'high', 'low', 'close'])

def test_crcl_logic():
    print("Starting isolation test for CRCL...")
    
    engine = BacktestEngine()
    eval_config = BacktestConfig(eval_days=20, engine_version="v1", neutral_band_pct=1.0)
    
    # 模拟 CRCL 的数据
    analysis_date = date(2025, 11, 15)
    start_price = 84.0
    
    # 构造 20 天的模拟 K 线
    from datetime import timedelta
    forward_bars = [
        SimpleBar(analysis_date + timedelta(days=i+1), start_price + i, start_price - i, start_price + i*0.5)
        for i in range(20)
    ]
    
    print(f"Calling evaluate_single for CRCL at {analysis_date}...")
    try:
        res = engine.evaluate_single(
            operation_advice="buy",
            analysis_date=analysis_date,
            start_price=start_price,
            forward_bars=forward_bars,
            stop_loss=None,
            take_profit=None,
            config=eval_config
        )
        print(f"Success! ROI: {res.get('stock_return_pct')}%")
    except Exception as e:
        print(f"Caught exception: {e}")

if __name__ == "__main__":
    test_crcl_logic()
