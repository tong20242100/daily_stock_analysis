# -*- coding: utf-8 -*-
import logging
import requests
from typing import List, Dict, Any, Optional

from .base import BaseFetcher
from .realtime_types import UnifiedRealtimeQuote, RealtimeSource
from .realtime_types import safe_float, safe_int

logger = logging.getLogger(__name__)

class TiingoFetcher(BaseFetcher):
    """
    Tiingo Data Fetcher
    Provides high-quality US stock news with sentiment.
    """
    def __init__(self, api_key: str):
        super().__init__()
        self.api_key = api_key
        self.base_url = "https://api.tiingo.com/tiingo"
        self.name = "TiingoFetcher"
        self.priority = 5

    def _get(self, endpoint: str, params: Dict[str, Any] = None) -> Optional[Any]:
        if not self.api_key:
            return None
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Token {self.api_key}'
        }
        
        try:
            response = requests.get(f"{self.base_url}/{endpoint}", headers=headers, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.debug(f"[Tiingo] Request failed {endpoint}: {e}")
            return None

    def get_news(self, tickers: List[str], limit: int = 10) -> List[Dict[str, Any]]:
        """Get latest news for tickers."""
        params = {
            "tickers": ",".join(tickers),
            "limit": limit
        }
        data = self._get("news", params=params)
        return data if isinstance(data, list) else []

    def get_realtime_quote(self, stock_code: str) -> Optional[UnifiedRealtimeQuote]:
        """Fetch real-time IEX quote from Tiingo."""
        data = self._get(f"iex/{stock_code}")
        if not data or not isinstance(data, list) or len(data) == 0:
            return None
            
        quote = data[0]
        # Tiingo IEX quote fields
        return UnifiedRealtimeQuote(
            code=stock_code,
            name=stock_code,
            source=RealtimeSource.OTHER,
            price=safe_float(quote.get('last')),
            change_amount=None, # Needs manual calculation
            change_pct=None,
            volume=safe_int(quote.get('volume')),
            high=safe_float(quote.get('high')),
            low=safe_float(quote.get('low')),
            open_price=safe_float(quote.get('open')),
            pre_close=safe_float(quote.get('prevClose'))
        )

    def _fetch_raw_data(self, stock_code: str, start_date: str, end_date: str) -> Any:
        return None

    def _normalize_data(self, df: Any, stock_code: str) -> Any:
        return None
