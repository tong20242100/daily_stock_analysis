# -*- coding: utf-8 -*-
import logging
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from .base import BaseFetcher
from .realtime_types import UnifiedRealtimeQuote, RealtimeSource
from .realtime_types import safe_float, safe_int

logger = logging.getLogger(__name__)

class FinnhubFetcher(BaseFetcher):
    """
    Finnhub.io Data Fetcher
    Provides US fundamental data, analyst recommendations, and insider sentiment.
    """
    def __init__(self, api_key: str):
        super().__init__()
        self.api_key = api_key
        self.base_url = "https://finnhub.io/api/v1"
        self.name = "FinnhubFetcher"
        self.priority = 4  # Higher than Yfinance for fundamentals

    def _get(self, endpoint: str, params: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        
        final_params = {"token": self.api_key}
        if params:
            final_params.update(params)
        
        try:
            response = requests.get(f"{self.base_url}/{endpoint}", params=final_params, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.debug(f"[Finnhub] Request failed {endpoint}: {e}")
            return None

    def get_realtime_quote(self, stock_code: str) -> Optional[UnifiedRealtimeQuote]:
        """Fetch real-time quote from Finnhub."""
        data = self._get("quote", {"symbol": stock_code})
        if not data or not data.get('c'):
            return None
            
        # c: Current price, d: Change, dp: Percent change, v: Volume
        return UnifiedRealtimeQuote(
            code=stock_code,
            name=stock_code,  # Finnhub doesn't provide name in quote
            source=RealtimeSource.OTHER,
            price=safe_float(data.get('c')),
            change_amount=safe_float(data.get('d')),
            change_pct=safe_float(data.get('dp')),
            volume=safe_int(data.get('v')),
            high=safe_float(data.get('h')),
            low=safe_float(data.get('l')),
            open_price=safe_float(data.get('o')),
            pre_close=safe_float(data.get('pc'))
        )

    def get_analyst_recommendations(self, symbol: str) -> List[Dict[str, Any]]:
        """Get latest analyst recommendations."""
        data = self._get("stock/recommendation", {"symbol": symbol})
        return data if isinstance(data, list) else []

    def get_insider_sentiment(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get insider sentiment (alternative to chips distribution)."""
        # Fetch last 3 months
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
        data = self._get("stock/insider-sentiment", {"symbol": symbol, "from": start_date, "to": end_date})
        if data and data.get('data'):
            return data
        return None

    def get_company_profile(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get basic company information (Market Cap, Industry, etc)."""
        return self._get("stock/profile2", {"symbol": symbol})

    def _fetch_raw_data(self, stock_code: str, start_date: str, end_date: str) -> Any:
        return None

    def _normalize_data(self, df: Any, stock_code: str) -> Any:
        return None
