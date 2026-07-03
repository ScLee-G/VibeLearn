#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化交易系统 - 数据获取模块
支持akshare真实A股数据获取，内置模拟数据降级方案
"""

import logging
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Dict, List

from quant_config import QuantConfig, DataConfig

logger = logging.getLogger(__name__)

try:
    import akshare as ak
    HAS_AKSHARE = True
except ImportError:
    HAS_AKSHARE = False
    logger.info("akshare未安装，将使用模拟数据。安装命令: pip install akshare")


class StockDataFetcher:
    def __init__(self, config: QuantConfig):
        self.config = config
        self.data_cfg: DataConfig = config.data
        self._cache: Dict[str, pd.DataFrame] = {}

    def get_stock_data(self, stock_code: str, start_date: Optional[str] = None,
                       end_date: Optional[str] = None) -> pd.DataFrame:
        """
        获取股票日线数据
        Args:
            stock_code: 股票代码(6位)
            start_date: 开始日期 YYYYMMDD
            end_date: 结束日期 YYYYMMDD
        Returns:
            DataFrame with columns: date, open, high, low, close, volume
        """
        cache_key = f"{stock_code}_{start_date}_{end_date}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        if not start_date:
            start_date = self.data_cfg.start_date.replace("-", "")
        if not end_date:
            end_date = datetime.now().strftime("%Y%m%d")

        if self.data_cfg.use_real_data and HAS_AKSHARE:
            df = self._fetch_real_data(stock_code, start_date, end_date)
            if df is not None and not df.empty:
                self._cache[cache_key] = df
                return df
            logger.warning(f"获取{stock_code}真实数据失败，降级为模拟数据")

        df = self._generate_mock_data(stock_code, start_date, end_date)
        self._cache[cache_key] = df
        return df

    def _fetch_real_data(self, stock_code: str, start_date: str,
                         end_date: str) -> Optional[pd.DataFrame]:
        """通过akshare获取真实A股数据"""
        try:
            df = ak.stock_zh_a_hist(
                symbol=stock_code,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust="qfq"
            )
            if df is None or df.empty:
                return None

            df = df.rename(columns={
                "日期": "date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
                "涨跌幅": "pct_change",
                "换手率": "turnover",
            })
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date").reset_index(drop=True)
            required = ["date", "open", "high", "low", "close", "volume"]
            return df[required + [c for c in df.columns if c not in required]]
        except Exception as e:
            logger.error(f"akshare获取{stock_code}数据异常: {e}")
            return None

    def _generate_mock_data(self, stock_code: str, start_date: str,
                            end_date: str) -> pd.DataFrame:
        """
        生成模拟K线数据（几何布朗运动 + 均值回归特征）
        用于无akshare环境下的策略回测演示
        """
        np.random.seed(hash(stock_code) % 2**31)

        try:
            start = datetime.strptime(start_date, "%Y%m%d")
        except ValueError:
            start = datetime.strptime(self.data_cfg.start_date, "%Y-%m-%d")
        try:
            end = datetime.strptime(end_date, "%Y%m%d")
        except ValueError:
            end = datetime.now()

        dates = pd.bdate_range(start, end)
        n = len(dates)
        if n == 0:
            n = 250
            dates = pd.bdate_range(start, start + timedelta(days=365))

        mean_price = self.data_cfg.mock_price_mean * (1 + (hash(stock_code) % 100) / 100)
        vol = self.data_cfg.mock_price_volatility
        drift = 0.0002

        returns = np.random.normal(drift, vol, n)
        prices = [mean_price]
        for i in range(1, n):
            mean_reversion = 0.001 * (mean_price - prices[-1]) / mean_price
            shock = returns[i] + mean_reversion
            prices.append(prices[-1] * (1 + shock))
        prices = np.array(prices)

        opens = prices * (1 + np.random.normal(0, vol * 0.3, n))
        highs = np.maximum(opens, prices) * (1 + np.abs(np.random.normal(0, vol * 0.5, n)))
        lows = np.minimum(opens, prices) * (1 - np.abs(np.random.normal(0, vol * 0.5, n)))
        base_volume = 1000000 + (hash(stock_code) % 5000000)
        volumes = np.random.lognormal(np.log(base_volume), 0.5, n).astype(int)
        pct_changes = np.concatenate([[0], np.diff(prices) / prices[:-1] * 100])

        df = pd.DataFrame({
            "date": dates[:n],
            "open": np.round(opens[:n], 2),
            "high": np.round(highs[:n], 2),
            "low": np.round(lows[:n], 2),
            "close": np.round(prices[:n], 2),
            "volume": volumes[:n],
            "pct_change": np.round(pct_changes[:n], 2),
        })
        return df

    def get_batch_data(self, stock_codes: List[str],
                       start_date: Optional[str] = None,
                       end_date: Optional[str] = None) -> Dict[str, pd.DataFrame]:
        """批量获取多只股票数据"""
        result = {}
        for code in stock_codes:
            try:
                result[code] = self.get_stock_data(code, start_date, end_date)
            except Exception as e:
                logger.error(f"获取{code}数据失败: {e}")
        return result

    def get_latest_price(self, stock_code: str) -> Optional[float]:
        """获取最新价格"""
        df = self.get_stock_data(stock_code)
        if df is not None and not df.empty:
            return float(df["close"].iloc[-1])
        return None

    @staticmethod
    def is_available() -> bool:
        return HAS_AKSHARE
