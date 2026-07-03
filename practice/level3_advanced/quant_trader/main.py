#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI增强量化交易系统 - 主入口
功能：
1. 分析股票池最新信号（scan）
2. 执行策略回测（backtest）
3. 生成交易报告（report）

使用方式：
    python main.py scan                 # 扫描最新信号
    python main.py backtest             # 执行回测（默认股票池）
    python main.py backtest --stocks 000001 600519  # 指定股票
    python main.py report               # 生成报告
"""

import os
import sys
import argparse
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import numpy as np

from quant_config import QuantConfig
from backtester import Backtester

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("quant_trader")


def setup_output_dir(config: QuantConfig) -> Path:
    output_dir = Path(config.backtest.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def cmd_scan(config: QuantConfig, stock_codes=None):
    """扫描最新交易信号"""
    logger.info("=" * 60)
    logger.info("📊 AI增强量化交易系统 - 信号扫描")
    logger.info("=" * 60)

    bt = Backtester(config)
    if stock_codes:
        codes = stock_codes
    else:
        codes = config.stock_pool.default_stocks[:10]

    logger.info(f"正在扫描 {len(codes)} 只股票...")
    signals = bt.get_current_signals(codes)

    if signals.empty:
        logger.warning("未获取到任何信号数据")
        return

    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 30)

    print("\n" + "=" * 100)
    print("📈 最新交易信号汇总")
    print("=" * 100)
    print(signals.to_string(index=False))
    print("=" * 100)

    buy_signals = signals[signals["AI信号"].isin(["buy", "strong_buy"])]
    sell_signals = signals[signals["AI信号"].isin(["sell", "strong_sell"])]

    print(f"\n🟢 买入信号: {len(buy_signals)} 只")
    for _, row in buy_signals.iterrows():
        print(f"   {row['代码']} {row['名称']} | 价:{row['最新价']} | "
              f"综合:{row['综合得分']:.2f} | AI:{row['AI分析']}")

    print(f"\n🔴 卖出信号: {len(sell_signals)} 只")
    for _, row in sell_signals.iterrows():
        print(f"   {row['代码']} {row['名称']} | 价:{row['最新价']} | "
              f"综合:{row['综合得分']:.2f} | AI:{row['AI分析']}")

    output_dir = setup_output_dir(config)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = output_dir / f"signals_{ts}.csv"
    signals.to_csv(csv_path, index=False, encoding="utf-8-sig")
    logger.info(f"信号已保存至: {csv_path}")


def cmd_backtest(config: QuantConfig, stock_codes=None, start_date=None, end_date=None):
    """执行策略回测"""
    logger.info("=" * 60)
    logger.info("📊 AI增强量化交易系统 - 策略回测")
    logger.info("=" * 60)

    bt = Backtester(config)
    if stock_codes:
        codes = stock_codes
    else:
        codes = config.stock_pool.default_stocks

    logger.info(f"回测股票池: {len(codes)} 只")
    logger.info(f"初始资金: {config.strategy.initial_capital:,.0f}")
    logger.info(f"AI模式: {'开启' if config.ai.enabled else '关闭'}")

    bt.load_data(codes, start_date, end_date)
    report = bt.run()

    if not report:
        logger.error("回测失败，请检查数据")
        return report

    print("\n" + "=" * 60)
    print("📋 回测结果报告")
    print("=" * 60)

    metrics = [
        ("初始资金", f"{report['initial_capital']:,.0f}"),
        ("最终权益", f"{report['final_value']:,.0f}"),
        ("总收益率", f"{report['total_return']*100:.2f}%"),
        ("年化收益率", f"{report['annual_return']*100:.2f}%"),
        ("夏普比率", f"{report['sharpe_ratio']:.2f}"),
        ("最大回撤", f"{report['max_drawdown']*100:.2f}%"),
        ("年化波动率", f"{report['annual_volatility']*100:.2f}%"),
        ("总交易次数", f"{report['total_trades']}"),
        ("胜率", f"{report['win_rate']*100:.1f}%"),
        ("平均盈利", f"{report['avg_win_pct']*100:.2f}%"),
        ("平均亏损", f"{report['avg_loss_pct']*100:.2f}%"),
        ("盈亏比", f"{report['profit_factor']:.2f}" if report['profit_factor'] != float('inf') else "∞"),
        ("期末持仓", f"{report['final_positions']} 只"),
        ("期末现金", f"{report['final_cash']:,.0f}"),
    ]

    for label, value in metrics:
        print(f"  {label:<12} {value}")

    print("=" * 60)

    if report["trades"]:
        sell_trades = [t for t in report["trades"] if t.action == "SELL"]
        if sell_trades:
            print(f"\n📝 最近5笔平仓交易:")
            for t in sell_trades[-5:]:
                pnl_icon = "🟢" if t.pnl > 0 else "🔴"
                print(f"  {pnl_icon} {t.date} {t.stock_code} {t.stock_name} "
                      f"@{t.price:.2f} 盈亏:{t.pnl:+,.0f}({t.pnl_pct*100:+.1f}%) - {t.reason[:30]}")

    output_dir = setup_output_dir(config)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    if report.get("trade_log") is not None:
        csv_path = output_dir / f"trades_{ts}.csv"
        report["trade_log"].to_csv(csv_path, index=False, encoding="utf-8-sig")
        logger.info(f"交易记录已保存至: {csv_path}")

    equity_path = output_dir / f"equity_{ts}.csv"
    eq_df = pd.DataFrame({
        "date": [s.date for s in report["snapshots"]],
        "total_value": [s.total_value for s in report["snapshots"]],
        "cash": [s.cash for s in report["snapshots"]],
        "positions_value": [s.positions_value for s in report["snapshots"]],
        "daily_return": [s.daily_return for s in report["snapshots"]],
    })
    eq_df.to_csv(equity_path, index=False, encoding="utf-8-sig")
    logger.info(f"权益曲线已保存至: {equity_path}")

    return report


def main():
    parser = argparse.ArgumentParser(description="AI增强量化交易系统")
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    subparsers.add_parser("scan", help="扫描最新交易信号")

    bt_parser = subparsers.add_parser("backtest", help="执行策略回测")
    bt_parser.add_argument("--stocks", nargs="*", help="股票代码列表")
    bt_parser.add_argument("--start", type=str, help="开始日期 YYYYMMDD")
    bt_parser.add_argument("--end", type=str, help="结束日期 YYYYMMDD")
    bt_parser.add_argument("--no-real-data", action="store_true", help="不使用真实数据（使用模拟数据）")
    bt_parser.add_argument("--no-ai", action="store_true", help="禁用AI分析（纯技术指标）")
    bt_parser.add_argument("--capital", type=float, help="初始资金")

    rp_parser = subparsers.add_parser("report", help="生成回测报告（默认运行回测并输出报告）")
    rp_parser.add_argument("--stocks", nargs="*", help="股票代码列表")

    args = parser.parse_args()
    config = QuantConfig()

    if args.command == "scan":
        cmd_scan(config, getattr(args, "stocks", None))
    elif args.command == "backtest":
        if getattr(args, "no_real_data", False):
            config.data.use_real_data = False
        if getattr(args, "no_ai", False):
            config.ai.enabled = False
        if getattr(args, "capital", None):
            config.strategy.initial_capital = args.capital
        cmd_backtest(config, args.stocks, args.start, args.end)
    elif args.command == "report":
        report = cmd_backtest(config, args.stocks)
    else:
        parser.print_help()
        print("\n💡 快速开始:")
        print("  python main.py scan               # 扫描最新信号")
        print("  python main.py backtest           # 运行回测（默认股票池）")
        print("  python main.py backtest --no-real-data  # 使用模拟数据回测")
        print("  python main.py backtest --no-ai   # 纯技术指标（无AI增强）")


if __name__ == "__main__":
    main()
