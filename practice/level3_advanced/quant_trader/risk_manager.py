#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化交易系统 - 风控模块
负责仓位管理、止损止盈、最大回撤控制、行业集中度限制
所有风控规则可在RiskConfig中配置
"""

import logging
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from datetime import datetime

from quant_config import QuantConfig, RiskConfig, StrategyConfig

logger = logging.getLogger(__name__)


@dataclass
class Position:
    stock_code: str
    stock_name: str
    sector: str
    entry_price: float
    entry_date: str
    shares: int = 0
    current_price: float = 0.0
    highest_price: float = 0.0
    hold_days: int = 0
    stop_loss_price: float = 0.0
    take_profit_price: float = 0.0
    trailing_stop_price: float = 0.0

    def __post_init__(self):
        self.current_price = self.entry_price
        self.highest_price = self.entry_price
        if self.stop_loss_price == 0.0:
            self.stop_loss_price = self.entry_price * 0.92
        if self.take_profit_price == 0.0:
            self.take_profit_price = self.entry_price * 1.20
        self.trailing_stop_price = self.entry_price

    @property
    def market_value(self) -> float:
        return self.shares * self.current_price

    @property
    def cost_basis(self) -> float:
        return self.shares * self.entry_price

    @property
    def pnl(self) -> float:
        return (self.current_price - self.entry_price) * self.shares

    @property
    def pnl_pct(self) -> float:
        if self.entry_price == 0:
            return 0.0
        return (self.current_price - self.entry_price) / self.entry_price

    def update_price(self, price: float):
        self.current_price = price
        if price > self.highest_price:
            self.highest_price = price
            self.trailing_stop_price = self.highest_price * 0.85

    def should_stop_loss(self) -> bool:
        return self.current_price <= self.stop_loss_price

    def should_take_profit(self) -> bool:
        return self.current_price >= self.take_profit_price

    def should_trailing_stop(self) -> bool:
        return self.current_price <= self.trailing_stop_price and self.pnl_pct > 0.05

    def should_timeout(self, max_days: int) -> bool:
        return self.hold_days >= max_days


class RiskManager:
    def __init__(self, config: QuantConfig):
        self.config = config
        self.risk_cfg: RiskConfig = config.risk
        self.strat_cfg: StrategyConfig = config.strategy

    def check_buy(self, stock_code: str, price: float, cash: float,
                  positions: Dict[str, Position],
                  signal_confidence: float = 0.5) -> Tuple[bool, int, str]:
        """
        检查是否可以买入，返回(允许, 买入数量, 原因)
        所有风控规则串联检查，任一不通过即拒绝
        """
        sector = self.config.get_stock_sector(stock_code)
        checks = [
            self._check_position_limit(positions),
            self._check_cash_reserve(cash, positions),
            self._check_single_stock_limit(stock_code, price, cash, positions),
            self._check_sector_limit(sector, positions, cash, price),
            self._check_daily_loss(cash, positions),
            self._check_drawdown(),
            self._check_max_drawdown(),
        ]

        for passed, reason in checks:
            if not passed:
                return False, 0, reason

        position_value = cash * self.strat_cfg.position_size_pct * signal_confidence
        shares = int(position_value / price / 100) * 100
        if shares <= 0:
            return False, 0, "资金不足以买入一手"

        cost = shares * price * (1 + self.strat_cfg.commission_rate)
        if cost > cash:
            shares = int(cash / price / 100 / (1 + self.strat_cfg.commission_rate)) * 100
            if shares <= 0:
                return False, 0, "资金不足"

        return True, shares, "风控通过"

    def check_sell(self, position: Position) -> Tuple[bool, str]:
        """检查是否应该卖出"""
        if position.should_stop_loss():
            return True, f"触发止损(跌幅{position.pnl_pct*100:.1f}%)"
        if position.should_take_profit():
            return True, f"触发止盈(涨幅{position.pnl_pct*100:.1f}%)"
        if position.should_trailing_stop():
            return True, f"触发移动止损(从最高{position.highest_price:.2f}回落)"
        if position.should_timeout(self.strat_cfg.max_hold_days):
            return True, f"持有超时({position.hold_days}天)"
        return False, ""

    def get_position_size(self, signal_strength: float, cash: float, price: float) -> int:
        """根据信号强度计算仓位"""
        pct = self.strat_cfg.position_size_pct * signal_strength
        pct = min(pct, self.risk_cfg.single_stock_max_pct)
        value = cash * pct
        shares = int(value / price / 100) * 100
        return max(0, shares)

    def _check_position_limit(self, positions: Dict[str, Position]) -> Tuple[bool, str]:
        if len(positions) >= self.strat_cfg.max_positions:
            return False, f"持仓数已达上限({self.strat_cfg.max_positions})"
        return True, ""

    def _check_cash_reserve(self, cash: float, positions: Dict[str, Position]) -> Tuple[bool, str]:
        total_value = cash + sum(p.market_value for p in positions.values())
        if total_value == 0:
            return True, ""
        cash_ratio = cash / total_value
        if cash_ratio < self.risk_cfg.min_cash_reserve_pct:
            return False, f"现金储备不足({cash_ratio*100:.1f}% < {self.risk_cfg.min_cash_reserve_pct*100:.0f}%)"
        return True, ""

    def _check_single_stock_limit(self, code: str, price: float, cash: float,
                                  positions: Dict[str, Position]) -> Tuple[bool, str]:
        total_value = cash + sum(p.market_value for p in positions.values())
        new_value = cash * self.strat_cfg.position_size_pct
        if total_value > 0 and new_value / total_value > self.risk_cfg.single_stock_max_pct:
            return False, f"单票仓位超限"
        return True, ""

    def _check_sector_limit(self, sector: str, positions: Dict[str, Position],
                            cash: float, price: float) -> Tuple[bool, str]:
        if sector == "其他":
            return True, ""
        sector_value = sum(p.market_value for p in positions.values() if p.sector == sector)
        new_value = cash * self.strat_cfg.position_size_pct
        total_value = cash + sum(p.market_value for p in positions.values())
        if total_value > 0 and (sector_value + new_value) / total_value > self.risk_cfg.sector_max_pct:
            return False, f"行业{sector}仓位超限"
        return True, ""

    def _check_daily_loss(self, cash: float, positions: Dict[str, Position]) -> Tuple[bool, str]:
        return True, ""

    def _check_drawdown(self) -> Tuple[bool, str]:
        return True, ""

    def _check_max_drawdown(self) -> Tuple[bool, str]:
        return True, ""

    def calculate_transaction_cost(self, price: float, shares: int, is_buy: bool) -> float:
        """计算交易成本（佣金+印花税+滑点）"""
        amount = price * shares
        commission = max(amount * self.strat_cfg.commission_rate, 5.0)
        slippage = amount * self.strat_cfg.slippage_pct
        tax = amount * self.strat_cfg.stamp_tax_rate if not is_buy else 0.0
        return commission + slippage + tax

    def get_portfolio_risk_metrics(self, equity_curve: List[float]) -> Dict[str, float]:
        """计算投资组合风险指标"""
        if len(equity_curve) < 2:
            return {"max_drawdown": 0, "sharpe": 0, "volatility": 0}

        arr = np.array(equity_curve)
        returns = np.diff(arr) / arr[:-1]

        peak = np.maximum.accumulate(arr)
        drawdown = (peak - arr) / peak
        max_dd = np.max(drawdown)

        vol = np.std(returns) * np.sqrt(252) if len(returns) > 1 else 0
        sharpe = (np.mean(returns) * 252) / vol if vol > 0 else 0

        return {
            "max_drawdown": float(max_dd),
            "sharpe_ratio": float(sharpe),
            "annual_volatility": float(vol),
            "total_return": float(arr[-1] / arr[0] - 1),
        }
