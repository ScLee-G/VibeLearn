#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化交易系统 - 配置文件
所有策略参数、风控参数、数据配置统一管理
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class DataConfig:
    use_real_data: bool = True
    start_date: str = "2024-01-01"
    end_date: str = ""
    default_period: str = "daily"
    mock_price_mean: float = 50.0
    mock_price_volatility: float = 0.02


@dataclass
class IndicatorConfig:
    sma_short: int = 5
    sma_long: int = 20
    ema_short: int = 12
    ema_long: int = 26
    macd_signal: int = 9
    rsi_period: int = 14
    rsi_oversold: float = 30.0
    rsi_overbought: float = 70.0
    bollinger_period: int = 20
    bollinger_std: float = 2.0
    atr_period: int = 14
    volume_ma_period: int = 20


@dataclass
class StrategyConfig:
    initial_capital: float = 1000000.0
    position_size_pct: float = 0.2
    max_positions: int = 5
    commission_rate: float = 0.0003
    stamp_tax_rate: float = 0.001
    slippage_pct: float = 0.001
    stop_loss_pct: float = 0.08
    take_profit_pct: float = 0.20
    trailing_stop_pct: float = 0.15
    max_hold_days: int = 60
    signal_threshold: float = 0.6
    ai_signal_weight: float = 0.3
    tech_signal_weight: float = 0.7


@dataclass
class RiskConfig:
    max_drawdown_pct: float = 0.25
    daily_loss_limit_pct: float = 0.05
    single_stock_max_pct: float = 0.20
    sector_max_pct: float = 0.40
    min_cash_reserve_pct: float = 0.10
    max_volatility_pct: float = 0.03


@dataclass
class AIConfig:
    enabled: bool = True
    model: str = "deepseek-chat"
    api_key_env: str = "OPENAI_API_KEY"
    base_url_env: str = "OPENAI_BASE_URL"
    default_base_url: str = "https://api.deepseek.com/v1"
    temperature: float = 0.3
    max_tokens: int = 2000
    use_mock_when_unavailable: bool = True


@dataclass
class StockPoolConfig:
    default_stocks: List[str] = field(default_factory=lambda: [
        "000001", "600519", "000858", "601318", "600036",
        "000333", "600276", "002415", "601012", "300750",
        "002594", "600900", "601888", "000651", "600809",
    ])
    stock_names: dict = field(default_factory=lambda: {
        "000001": "平安银行",
        "600519": "贵州茅台",
        "000858": "五粮液",
        "601318": "中国平安",
        "600036": "招商银行",
        "000333": "美的集团",
        "600276": "恒瑞医药",
        "002415": "海康威视",
        "601012": "隆基绿能",
        "300750": "宁德时代",
        "002594": "比亚迪",
        "600900": "长江电力",
        "601888": "中国中免",
        "000651": "格力电器",
        "600809": "山西汾酒",
    })
    sector_map: dict = field(default_factory=lambda: {
        "000001": "银行", "600036": "银行",
        "600519": "白酒", "000858": "白酒", "600809": "白酒",
        "601318": "保险",
        "000333": "家电", "000651": "家电",
        "600276": "医药",
        "002415": "科技",
        "601012": "新能源", "300750": "新能源", "002594": "新能源",
        "600900": "电力",
        "601888": "消费",
    })


@dataclass
class BacktestConfig:
    benchmark: str = "000300"
    output_dir: str = "./quant_reports"
    save_trade_log: bool = True
    print_daily_report: bool = False
    plot_charts: bool = False


@dataclass
class QuantConfig:
    data: DataConfig = field(default_factory=DataConfig)
    indicator: IndicatorConfig = field(default_factory=IndicatorConfig)
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    stock_pool: StockPoolConfig = field(default_factory=StockPoolConfig)
    backtest: BacktestConfig = field(default_factory=BacktestConfig)

    def get_stock_name(self, code: str) -> str:
        return self.stock_pool.stock_names.get(code, code)

    def get_stock_sector(self, code: str) -> str:
        return self.stock_pool.sector_map.get(code, "其他")
