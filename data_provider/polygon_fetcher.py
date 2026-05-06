# -*- coding: utf-8 -*-
import logging
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from .base import BaseFetcher
from .realtime_types import UnifiedRealtimeQuote, RealtimeSource
from .realtime_types import safe_float, safe_int

logger = logging.getLogger(__name__)

class PolygonFetcher(BaseFetcher):
    """
    Polygon.io Data Fetcher
    Provides accurate US market indicators including volume ratio and turnover.
    """
    def __init__(self, api_key: str):
        super().__init__()
        self.api_key = api_key
        self.base_url = "https://api.polygon.io"
        self.name = "PolygonFetcher"
        self.priority = 4

    def _get(self, endpoint: str, params: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        
        final_params = {"apiKey": self.api_key}
        if params:
            final_params.update(params)
        
        try:
            response = requests.get(f"{self.base_url}{endpoint}", params=final_params, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.debug(f"[Polygon] Request failed {endpoint}: {e}")
            return None

    def get_realtime_quote(self, stock_code: str) -> Optional[UnifiedRealtimeQuote]:
        """Fetch latest tick/daily agg from Polygon."""
        # Use Snapshot API for latest price and change
        data = self._get(f"/v2/snapshot/locale/us/markets/stocks/tickers/{stock_code}")
        if not data or not data.get('ticker'):
            return None
            
        ticker = data['ticker']
        last_day = ticker.get('day', {})
        prev_day = ticker.get('prevDay', {})
        
        return UnifiedRealtimeQuote(
            code=stock_code,
            name=stock_code,
            source=RealtimeSource.OTHER,
            price=safe_float(ticker.get('lastTrade', {}).get('p')),
            change_amount=safe_float(ticker.get('todaysChange')),
            change_pct=safe_float(ticker.get('todaysChangePerc')),
            volume=safe_int(last_day.get('v')),
            high=safe_float(last_day.get('h')),
            low=safe_float(last_day.get('l')),
            open_price=safe_float(last_day.get('o')),
            pre_close=safe_float(prev_day.get('c'))
        )

    def get_ticker_details(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get ticker details including shares outstanding for turnover calculation."""
        data = self._get(f"/v3/reference/tickers/{symbol}")
        return data.get('results') if data else None

    def _fetch_raw_data(self, stock_code: str, start_date: str, end_date: str) -> Any:
        return None

    def _normalize_data(self, df: Any, stock_code: str) -> Any:
        return None
