#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化交易系统 - 技术指标计算模块
包含常用技术指标：MA/MACD/RSI/BOLL/ATR/KDJ/成交量等
所有指标基于pandas向量化实现，性能优化
"""

import numpy as np
import pandas as pd
from typing import Dict, Any

from quant_config import IndicatorConfig


class TechnicalIndicators:
    def __init__(self, config: IndicatorConfig):
        self.cfg = config

    def calculate_all(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算所有技术指标并返回增强后的DataFrame"""
        data = df.copy()
        data = self.calculate_ma(data)
        data = self.calculate_ema(data)
        data = self.calculate_macd(data)
        data = self.calculate_rsi(data)
        data = self.calculate_bollinger(data)
        data = self.calculate_atr(data)
        data = self.calculate_kdj(data)
        data = self.calculate_volume_indicators(data)
        data = self.calculate_returns(data)
        return data

    def calculate_ma(self, df: pd.DataFrame) -> pd.DataFrame:
        """简单移动平均线 SMA"""
        df[f"sma_{self.cfg.sma_short}"] = df["close"].rolling(self.cfg.sma_short).mean()
        df[f"sma_{self.cfg.sma_long}"] = df["close"].rolling(self.cfg.sma_long).mean()
        df["ma_bullish"] = (df[f"sma_{self.cfg.sma_short}"] > df[f"sma_{self.cfg.sma_long}"]).astype(int)
        df["ma_cross_up"] = ((df[f"sma_{self.cfg.sma_short}"] > df[f"sma_{self.cfg.sma_long}"]) &
                             (df[f"sma_{self.cfg.sma_short}"].shift(1) <= df[f"sma_{self.cfg.sma_long}"].shift(1))).astype(int)
        df["ma_cross_down"] = ((df[f"sma_{self.cfg.sma_short}"] < df[f"sma_{self.cfg.sma_long}"]) &
                               (df[f"sma_{self.cfg.sma_short}"].shift(1) >= df[f"sma_{self.cfg.sma_long}"].shift(1))).astype(int)
        return df

    def calculate_ema(self, df: pd.DataFrame) -> pd.DataFrame:
        """指数移动平均线 EMA"""
        df[f"ema_{self.cfg.ema_short}"] = df["close"].ewm(span=self.cfg.ema_short, adjust=False).mean()
        df[f"ema_{self.cfg.ema_long}"] = df["close"].ewm(span=self.cfg.ema_long, adjust=False).mean()
        return df

    def calculate_macd(self, df: pd.DataFrame) -> pd.DataFrame:
        """MACD指标"""
        ema_fast = df["close"].ewm(span=self.cfg.ema_short, adjust=False).mean()
        ema_slow = df["close"].ewm(span=self.cfg.ema_long, adjust=False).mean()
        df["macd_dif"] = ema_fast - ema_slow
        df["macd_dea"] = df["macd_dif"].ewm(span=self.cfg.macd_signal, adjust=False).mean()
        df["macd_hist"] = 2 * (df["macd_dif"] - df["macd_dea"])
        df["macd_gold_cross"] = ((df["macd_dif"] > df["macd_dea"]) &
                                 (df["macd_dif"].shift(1) <= df["macd_dea"].shift(1))).astype(int)
        df["macd_death_cross"] = ((df["macd_dif"] < df["macd_dea"]) &
                                  (df["macd_dif"].shift(1) >= df["macd_dea"].shift(1))).astype(int)
        return df

    def calculate_rsi(self, df: pd.DataFrame) -> pd.DataFrame:
        """RSI相对强弱指标"""
        period = self.cfg.rsi_period
        delta = df["close"].diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        df["rsi"] = 100 - (100 / (1 + rs))
        df["rsi"] = df["rsi"].fillna(50)
        df["rsi_oversold"] = (df["rsi"] < self.cfg.rsi_oversold).astype(int)
        df["rsi_overbought"] = (df["rsi"] > self.cfg.rsi_overbought).astype(int)
        return df

    def calculate_bollinger(self, df: pd.DataFrame) -> pd.DataFrame:
        """布林带"""
        period = self.cfg.bollinger_period
        std = self.cfg.bollinger_std
        df["boll_mid"] = df["close"].rolling(period).mean()
        rolling_std = df["close"].rolling(period).std()
        df["boll_upper"] = df["boll_mid"] + std * rolling_std
        df["boll_lower"] = df["boll_mid"] - std * rolling_std
        df["boll_width"] = (df["boll_upper"] - df["boll_lower"]) / df["boll_mid"]
        df["boll_touch_lower"] = (df["close"] <= df["boll_lower"] * 1.005).astype(int)
        df["boll_touch_upper"] = (df["close"] >= df["boll_upper"] * 0.995).astype(int)
        return df

    def calculate_atr(self, df: pd.DataFrame) -> pd.DataFrame:
        """ATR平均真实波幅"""
        period = self.cfg.atr_period
        high_low = df["high"] - df["low"]
        high_close = (df["high"] - df["close"].shift(1)).abs()
        low_close = (df["low"] - df["close"].shift(1)).abs()
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        df["atr"] = tr.rolling(period).mean()
        df["atr_pct"] = df["atr"] / df["close"]
        return df

    def calculate_kdj(self, df: pd.DataFrame) -> pd.DataFrame:
        """KDJ指标"""
        low_n = df["low"].rolling(9).min()
        high_n = df["high"].rolling(9).max()
        rsv = (df["close"] - low_n) / (high_n - low_n).replace(0, np.nan) * 100
        rsv = rsv.fillna(50)
        df["kdj_k"] = rsv.ewm(alpha=1 / 3, adjust=False).mean()
        df["kdj_d"] = df["kdj_k"].ewm(alpha=1 / 3, adjust=False).mean()
        df["kdj_j"] = 3 * df["kdj_k"] - 2 * df["kdj_d"]
        df["kdj_gold"] = ((df["kdj_k"] > df["kdj_d"]) &
                          (df["kdj_k"].shift(1) <= df["kdj_d"].shift(1))).astype(int)
        df["kdj_death"] = ((df["kdj_k"] < df["kdj_d"]) &
                           (df["kdj_k"].shift(1) >= df["kdj_d"].shift(1))).astype(int)
        return df

    def calculate_volume_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """成交量指标"""
        period = self.cfg.volume_ma_period
        df["volume_ma"] = df["volume"].rolling(period).mean()
        df["volume_ratio"] = df["volume"] / df["volume_ma"].replace(0, np.nan)
        df["volume_ratio"] = df["volume_ratio"].fillna(1.0)
        df["volume_breakout"] = (df["volume_ratio"] > 2.0).astype(int)
        if "pct_change" not in df.columns:
            df["pct_change"] = df["close"].pct_change() * 100
        df["volume_price_confirm"] = ((df["pct_change"] > 0) & (df["volume_ratio"] > 1.2)).astype(int)
        return df

    def calculate_returns(self, df: pd.DataFrame) -> pd.DataFrame:
        """收益率与波动率"""
        df["daily_return"] = df["close"].pct_change()
        df["cum_return"] = (1 + df["daily_return"]).cumprod() - 1
        df["volatility_20"] = df["daily_return"].rolling(20).std() * np.sqrt(252)
        df["momentum_5"] = df["close"] / df["close"].shift(5) - 1
        df["momentum_20"] = df["close"] / df["close"].shift(20) - 1
        return df

    def get_latest_signals(self, df: pd.DataFrame) -> Dict[str, Any]:
        """获取最新交易日的技术信号汇总"""
        if df.empty:
            return {}
        last = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else last

        signals = {
            "price": float(last["close"]),
            "pct_change": float(last.get("pct_change", 0)),
            "rsi": float(last.get("rsi", 50)),
            "macd_hist": float(last.get("macd_hist", 0)),
            "boll_position": "middle",
            "ma_trend": "neutral",
            "volume_ratio": float(last.get("volume_ratio", 1.0)),
            "volatility": float(last.get("volatility_20", 0)),
            "tech_buy_signals": 0,
            "tech_sell_signals": 0,
            "signal_details": [],
        }

        if last.get("boll_touch_lower", 0) == 1:
            signals["boll_position"] = "lower"
            signals["tech_buy_signals"] += 1
            signals["signal_details"].append("价格触及布林下轨，超卖")
        elif last.get("boll_touch_upper", 0) == 1:
            signals["boll_position"] = "upper"
            signals["tech_sell_signals"] += 1
            signals["signal_details"].append("价格触及布林上轨，超买")

        if last.get("ma_bullish", 0) == 1:
            signals["ma_trend"] = "bullish"
            signals["tech_buy_signals"] += 1
        else:
            signals["ma_trend"] = "bearish"
            signals["tech_sell_signals"] += 1

        if last.get("ma_cross_up", 0) == 1:
            signals["tech_buy_signals"] += 2
            signals["signal_details"].append("均线金叉")
        if last.get("ma_cross_down", 0) == 1:
            signals["tech_sell_signals"] += 2
            signals["signal_details"].append("均线死叉")
        if last.get("macd_gold_cross", 0) == 1:
            signals["tech_buy_signals"] += 2
            signals["signal_details"].append("MACD金叉")
        if last.get("macd_death_cross", 0) == 1:
            signals["tech_sell_signals"] += 2
            signals["signal_details"].append("MACD死叉")
        if last.get("rsi_oversold", 0) == 1:
            signals["tech_buy_signals"] += 1
            signals["signal_details"].append("RSI超卖")
        if last.get("rsi_overbought", 0) == 1:
            signals["tech_sell_signals"] += 1
            signals["signal_details"].append("RSI超买")
        if last.get("kdj_gold", 0) == 1:
            signals["tech_buy_signals"] += 1
            signals["signal_details"].append("KDJ金叉")
        if last.get("kdj_death", 0) == 1:
            signals["tech_sell_signals"] += 1
            signals["signal_details"].append("KDJ死叉")
        if last.get("volume_breakout", 0) == 1 and last.get("pct_change", 0) > 0:
            signals["tech_buy_signals"] += 1
            signals["signal_details"].append("放量上涨")
        if last.get("volume_breakout", 0) == 1 and last.get("pct_change", 0) < 0:
            signals["tech_sell_signals"] += 1
            signals["signal_details"].append("放量下跌")

        total = signals["tech_buy_signals"] + signals["tech_sell_signals"]
        if total > 0:
            signals["tech_score"] = (signals["tech_buy_signals"] - signals["tech_sell_signals"]) / total
        else:
            signals["tech_score"] = 0.0

        return signals
