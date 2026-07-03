#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化交易系统 - 回测引擎
基于日线数据进行事件驱动回测，支持：
- 多股票组合回测
- AI增强信号融合
- 完整风控模块（止损/止盈/移动止损/超时平仓）
- 详细交易记录与绩效报告
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
from datetime import datetime
from dataclasses import dataclass, field

from quant_config import QuantConfig
from data_fetcher import StockDataFetcher
from indicators import TechnicalIndicators
from ai_strategy import AIStrategyAdvisor, AISignal, SignalAction
from risk_manager import RiskManager, Position

logger = logging.getLogger(__name__)


@dataclass
class Trade:
    date: str
    stock_code: str
    stock_name: str
    action: str
    price: float
    shares: int
    amount: float
    cost: float
    pnl: float = 0.0
    pnl_pct: float = 0.0
    reason: str = ""


@dataclass
class DailySnapshot:
    date: str
    total_value: float
    cash: float
    positions_value: float
    daily_return: float
    num_positions: int


class Backtester:
    def __init__(self, config: QuantConfig):
        self.config = config
        self.fetcher = StockDataFetcher(config)
        self.indicators = TechnicalIndicators(config.indicator)
        self.ai_advisor = AIStrategyAdvisor(config)
        self.risk_mgr = RiskManager(config)
        self.cash = config.strategy.initial_capital
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.equity_curve: List[float] = []
        self.daily_snapshots: List[DailySnapshot] = []
        self.all_stock_data: Dict[str, pd.DataFrame] = {}
        self.trade_log_df: Optional[pd.DataFrame] = None

    def load_data(self, stock_codes: List[str], start_date: Optional[str] = None,
                  end_date: Optional[str] = None):
        """加载所有股票数据并预计算指标"""
        logger.info(f"正在加载{len(stock_codes)}只股票数据...")
        self.all_stock_data = {}
        for code in stock_codes:
            try:
                df = self.fetcher.get_stock_data(code, start_date, end_date)
                if df is not None and len(df) > self.config.indicator.sma_long + 5:
                    df = self.indicators.calculate_all(df)
                    self.all_stock_data[code] = df
                    logger.info(f"  {code} {self.config.get_stock_name(code)}: {len(df)}条K线")
                else:
                    logger.warning(f"  {code} 数据不足，跳过")
            except Exception as e:
                logger.error(f"  {code} 加载失败: {e}")
        logger.info(f"数据加载完成，共{len(self.all_stock_data)}只股票")

    def run(self) -> Dict[str, Any]:
        """执行回测"""
        if not self.all_stock_data:
            logger.error("没有数据可供回测")
            return {}

        all_dates = self._get_common_dates()
        if len(all_dates) < 30:
            logger.error("共同交易日不足30天，无法回测")
            return {}

        logger.info(f"开始回测: {len(all_dates)}个交易日, {len(self.all_stock_data)}只股票")
        self.cash = self.config.strategy.initial_capital
        self.positions = {}
        self.trades = []
        self.equity_curve = []
        self.daily_snapshots = []

        prev_total = self.cash

        for date_idx, date in enumerate(all_dates):
            date_str = date.strftime("%Y-%m-%d")
            self._update_positions(date, date_str, date_idx)
            self._process_signals(date, date_str, date_idx, all_dates)
            self._take_snapshot(date_str, prev_total)
            current_total = self.cash + sum(p.market_value for p in self.positions.values())
            prev_total = current_total
            self.equity_curve.append(current_total)

        return self._generate_report()

    def _get_common_dates(self) -> List:
        """获取所有股票的共同交易日"""
        date_sets = [set(df["date"].tolist()) for df in self.all_stock_data.values()]
        if not date_sets:
            return []
        common = date_sets[0]
        for s in date_sets[1:]:
            common = common.intersection(s)
        return sorted(common)

    def _update_positions(self, date, date_str: str, idx: int):
        """更新持仓价格和持有天数，检查风控卖出信号"""
        for code in list(self.positions.keys()):
            pos = self.positions[code]
            df = self.all_stock_data.get(code)
            if df is None:
                continue
            day_data = df[df["date"] == date]
            if day_data.empty:
                continue
            price = float(day_data["close"].iloc[0])
            pos.update_price(price)
            pos.hold_days += 1

            should_sell, reason = self.risk_mgr.check_sell(pos)
            if should_sell:
                self._execute_sell(code, price, date_str, reason)

    def _process_signals(self, date, date_str: str, idx: int, all_dates: List):
        """处理所有股票的交易信号"""
        for code, df in self.all_stock_data.items():
            day_data = df[df["date"] == date]
            if day_data.empty:
                continue
            row_idx = day_data.index[0]
            if pd.isna(df.loc[row_idx, f"sma_{self.config.indicator.sma_long}"]):
                continue

            tech_signals = self.indicators.get_latest_signals(df.loc[:row_idx])
            stock_name = self.config.get_stock_name(code)

            ai_signal = self.ai_advisor.analyze(
                code, stock_name, tech_signals, None
            )
            combined = self.ai_advisor.combine_signals(tech_signals, ai_signal)
            action = combined["final_action"]

            if action in (SignalAction.STRONG_BUY, SignalAction.BUY):
                if code not in self.positions:
                    price = float(day_data["close"].iloc[0])
                    slippage = price * self.config.strategy.slippage_pct
                    buy_price = price * (1 + slippage)
                    signal_strength = combined["combined_score"]
                    can_buy, shares, reason = self.risk_mgr.check_buy(
                        code, buy_price, self.cash, self.positions,
                        signal_confidence=ai_signal.confidence
                    )
                    if can_buy and shares > 0:
                        self._execute_buy(code, stock_name, buy_price, shares,
                                          date_str, combined)
            elif action in (SignalAction.STRONG_SELL, SignalAction.SELL):
                if code in self.positions:
                    price = float(day_data["close"].iloc[0])
                    sell_price = price * (1 - self.config.strategy.slippage_pct)
                    reason = combined.get("ai_reasoning", "技术面+AI信号卖出")
                    self._execute_sell(code, sell_price, date_str, reason)

    def _execute_buy(self, code: str, name: str, price: float, shares: int,
                     date_str: str, combined: Dict):
        """执行买入"""
        cost = self.risk_mgr.calculate_transaction_cost(price, shares, is_buy=True)
        total_amount = price * shares + cost
        if total_amount > self.cash:
            shares = int((self.cash - cost) / price / 100) * 100
            if shares <= 0:
                return
            total_amount = price * shares + cost
        if shares <= 0:
            return

        sector = self.config.get_stock_sector(code)
        sl_pct = combined.get("stop_loss_pct", self.config.strategy.stop_loss_pct)
        tp_pct = combined.get("take_profit_pct", self.config.strategy.take_profit_pct)

        self.cash -= total_amount
        pos = Position(
            stock_code=code,
            stock_name=name,
            sector=sector,
            entry_price=price,
            entry_date=date_str,
            shares=shares,
            current_price=price,
            highest_price=price,
            stop_loss_price=price * (1 - sl_pct),
            take_profit_price=price * (1 + tp_pct),
            trailing_stop_price=price,
        )
        self.positions[code] = pos
        self.trades.append(Trade(
            date=date_str,
            stock_code=code,
            stock_name=name,
            action="BUY",
            price=price,
            shares=shares,
            amount=price * shares,
            cost=cost,
            reason=combined.get("ai_reasoning", "技术买入")[:100],
        ))

    def _execute_sell(self, code: str, price: float, date_str: str, reason: str):
        """执行卖出"""
        pos = self.positions.get(code)
        if pos is None:
            return
        cost = self.risk_mgr.calculate_transaction_cost(price, pos.shares, is_buy=False)
        proceeds = price * pos.shares - cost
        pnl = (price - pos.entry_price) * pos.shares - cost
        pnl_pct = pnl / (pos.entry_price * pos.shares) if pos.entry_price > 0 else 0
        self.cash += proceeds
        self.trades.append(Trade(
            date=date_str,
            stock_code=code,
            stock_name=pos.stock_name,
            action="SELL",
            price=price,
            shares=pos.shares,
            amount=price * pos.shares,
            cost=cost,
            pnl=pnl,
            pnl_pct=pnl_pct,
            reason=reason[:100],
        ))
        del self.positions[code]

    def _take_snapshot(self, date_str: str, prev_total: float):
        """记录每日快照"""
        positions_value = sum(p.market_value for p in self.positions.values())
        total = self.cash + positions_value
        daily_ret = (total - prev_total) / prev_total if prev_total > 0 else 0
        self.daily_snapshots.append(DailySnapshot(
            date=date_str,
            total_value=total,
            cash=self.cash,
            positions_value=positions_value,
            daily_return=daily_ret,
            num_positions=len(self.positions),
        ))

    def _generate_report(self) -> Dict[str, Any]:
        """生成回测报告"""
        if not self.equity_curve:
            return {}

        final_value = self.equity_curve[-1]
        initial = self.config.strategy.initial_capital
        total_return = (final_value - initial) / initial

        returns = pd.Series([s.daily_return for s in self.daily_snapshots])
        annual_return = (1 + total_return) ** (252 / max(len(returns), 1)) - 1

        risk_metrics = self.risk_mgr.get_portfolio_risk_metrics(self.equity_curve)

        winning_trades = [t for t in self.trades if t.action == "SELL" and t.pnl > 0]
        losing_trades = [t for t in self.trades if t.action == "SELL" and t.pnl <= 0]
        win_rate = len(winning_trades) / max(len(winning_trades) + len(losing_trades), 1)
        avg_win = np.mean([t.pnl_pct for t in winning_trades]) if winning_trades else 0
        avg_loss = np.mean([abs(t.pnl_pct) for t in losing_trades]) if losing_trades else 0
        profit_factor = (sum(t.pnl for t in winning_trades) /
                         abs(sum(t.pnl for t in losing_trades))) if losing_trades and sum(t.pnl for t in losing_trades) != 0 else float('inf')

        if self.trades:
            self.trade_log_df = pd.DataFrame([
                {
                    "date": t.date,
                    "code": t.stock_code,
                    "name": t.stock_name,
                    "action": t.action,
                    "price": round(t.price, 2),
                    "shares": t.shares,
                    "amount": round(t.amount, 2),
                    "cost": round(t.cost, 2),
                    "pnl": round(t.pnl, 2),
                    "pnl_pct": round(t.pnl_pct * 100, 2),
                    "reason": t.reason,
                }
                for t in self.trades
            ])

        return {
            "initial_capital": initial,
            "final_value": final_value,
            "total_return": total_return,
            "annual_return": annual_return,
            "sharpe_ratio": risk_metrics.get("sharpe_ratio", 0),
            "max_drawdown": risk_metrics.get("max_drawdown", 0),
            "annual_volatility": risk_metrics.get("annual_volatility", 0),
            "total_trades": len([t for t in self.trades if t.action == "SELL"]),
            "winning_trades": len(winning_trades),
            "losing_trades": len(losing_trades),
            "win_rate": win_rate,
            "avg_win_pct": avg_win,
            "avg_loss_pct": avg_loss,
            "profit_factor": profit_factor,
            "final_positions": len(self.positions),
            "final_cash": self.cash,
            "trades": self.trades,
            "equity_curve": self.equity_curve,
            "snapshots": self.daily_snapshots,
            "trade_log": self.trade_log_df,
        }

    def get_current_signals(self, stock_codes: Optional[List[str]] = None) -> pd.DataFrame:
        """获取最新交易日的交易信号（用于实盘参考）"""
        if stock_codes is None:
            stock_codes = list(self.all_stock_data.keys()) if self.all_stock_data else self.config.stock_pool.default_stocks

        if not self.all_stock_data:
            self.load_data(stock_codes)

        rows = []
        for code in stock_codes:
            df = self.all_stock_data.get(code)
            if df is None or df.empty:
                continue
            df = self.indicators.calculate_all(df) if "rsi" not in df.columns else df
            tech = self.indicators.get_latest_signals(df)
            name = self.config.get_stock_name(code)
            ai_sig = self.ai_advisor.analyze(code, name, tech)
            combined = self.ai_advisor.combine_signals(tech, ai_sig)

            rows.append({
                "代码": code,
                "名称": name,
                "最新价": round(tech["price"], 2),
                "涨跌幅%": round(tech.get("pct_change", 0), 2),
                "RSI": round(tech.get("rsi", 50), 1),
                "MACD柱": round(tech.get("macd_hist", 0), 4),
                "均线趋势": tech.get("ma_trend", ""),
                "量比": round(tech.get("volume_ratio", 1), 2),
                "技术得分": round(tech.get("tech_score", 0), 2),
                "AI信号": combined["final_action"].value,
                "AI置信度": round(combined["ai_confidence"], 2),
                "综合得分": round(combined["combined_score"], 2),
                "风险等级": combined["risk_level"],
                "建议仓位%": round(combined["suggested_position_pct"] * 100, 1),
                "AI分析": combined["ai_reasoning"][:80],
            })

        return pd.DataFrame(rows)
