#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
量化交易系统 - AI增强策略模块
利用大模型对技术信号进行二次分析和增强，生成智能交易决策
支持真实LLM调用与规则模拟降级
"""

import os
import json
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum

from quant_config import QuantConfig, AIConfig

logger = logging.getLogger(__name__)


class SignalAction(Enum):
    STRONG_BUY = "strong_buy"
    BUY = "buy"
    HOLD = "hold"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


@dataclass
class AISignal:
    action: SignalAction
    confidence: float
    reasoning: str
    risk_level: str = "medium"
    suggested_position_pct: float = 0.0
    stop_loss_pct: float = 0.08
    take_profit_pct: float = 0.20


class AIStrategyAdvisor:
    """AI策略顾问：基于LLM对技术信号进行智能分析"""

    def __init__(self, config: QuantConfig):
        self.config = config
        self.ai_cfg: AIConfig = config.ai
        self.client = None
        self._init_client()

    def _init_client(self):
        """初始化LLM客户端，失败时降级为模拟模式"""
        if not self.ai_cfg.enabled:
            logger.info("AI分析已禁用，使用纯技术指标策略")
            return

        api_key = os.getenv(self.ai_cfg.api_key_env, "")
        if not api_key:
            logger.info(f"未设置{self.ai_cfg.api_key_env}，AI模式降级为规则引擎")
            return

        try:
            import openai
            base_url = os.getenv(self.ai_cfg.base_url_env, self.ai_cfg.default_base_url)
            self.client = openai.OpenAI(api_key=api_key, base_url=base_url)
            logger.info(f"AI策略顾问已初始化 (model={self.ai_cfg.model})")
        except ImportError:
            logger.info("openai包未安装，AI模式降级为规则引擎")
        except Exception as e:
            logger.warning(f"AI客户端初始化失败: {e}，降级为规则引擎")

    def analyze(self, stock_code: str, stock_name: str,
                tech_signals: Dict[str, Any],
                market_context: Optional[Dict[str, Any]] = None) -> AISignal:
        """
        综合AI分析
        Args:
            stock_code: 股票代码
            stock_name: 股票名称
            tech_signals: 技术指标信号(来自indicators.py)
            market_context: 市场环境信息(可选)
        Returns:
            AISignal 交易信号
        """
        if self.client is None:
            return self._rule_based_analysis(tech_signals)

        try:
            prompt = self._build_prompt(stock_code, stock_name, tech_signals, market_context)
            response = self.client.chat.completions.create(
                model=self.ai_cfg.model,
                messages=[
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                temperature=self.ai_cfg.temperature,
                max_tokens=self.ai_cfg.max_tokens,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content
            return self._parse_ai_response(content, tech_signals)
        except Exception as e:
            logger.warning(f"AI分析失败({e})，使用规则引擎")
            return self._rule_based_analysis(tech_signals)

    def _get_system_prompt(self) -> str:
        return """你是一位专业的A股量化策略分析师，擅长结合技术指标和市场环境给出交易建议。
你的分析必须严格遵循以下原则：
1. 客观冷静，不追涨杀跌
2. 重视风控，建议必须包含止损止盈
3. 考虑A股T+1交易规则和涨跌停限制
4. 输出必须是合法JSON格式

输出JSON结构:
{
  "action": "strong_buy/buy/hold/sell/strong_sell",
  "confidence": 0.0-1.0之间的置信度,
  "reasoning": "详细分析理由，不超过200字",
  "risk_level": "low/medium/high",
  "suggested_position_pct": 建议仓位比例0.0-0.2,
  "stop_loss_pct": 建议止损比例0.03-0.15,
  "take_profit_pct": 建议止盈比例0.1-0.4
}"""

    def _build_prompt(self, code: str, name: str,
                      tech: Dict[str, Any],
                      market: Optional[Dict]) -> str:
        prompt = f"""请分析以下股票的技术面并给出交易建议：

【股票信息】
代码: {code}
名称: {name}
最新价: {tech.get('price', 'N/A')}
今日涨跌幅: {tech.get('pct_change', 0):.2f}%

【技术指标】
- RSI({self.config.indicator.rsi_period}): {tech.get('rsi', 50):.1f}
- MACD柱: {tech.get('macd_hist', 0):.4f}
- 均线趋势: {tech.get('ma_trend', 'neutral')}
- 布林带位置: {tech.get('boll_position', 'middle')}
- 量比: {tech.get('volume_ratio', 1):.2f}
- 20日年化波动率: {tech.get('volatility', 0)*100:.1f}%
- 技术买入信号数: {tech.get('tech_buy_signals', 0)}
- 技术卖出信号数: {tech.get('tech_sell_signals', 0)}
- 技术综合得分(-1到1): {tech.get('tech_score', 0):.2f}

【信号详情】
{chr(10).join('- ' + s for s in tech.get('signal_details', ['无']))}
"""
        if market:
            prompt += f"""
【市场环境】
- 大盘涨跌: {market.get('market_change', 'N/A')}%
- 市场情绪: {market.get('sentiment', 'N/A')}
- 行业热度: {market.get('sector_heat', 'N/A')}
"""
        prompt += "\n请基于以上数据给出JSON格式的交易建议。"
        return prompt

    def _parse_ai_response(self, content: str, tech_signals: Dict) -> AISignal:
        """解析AI返回的JSON响应"""
        try:
            data = json.loads(content)
            action_map = {
                "strong_buy": SignalAction.STRONG_BUY,
                "buy": SignalAction.BUY,
                "hold": SignalAction.HOLD,
                "sell": SignalAction.SELL,
                "strong_sell": SignalAction.STRONG_SELL,
            }
            action = action_map.get(data.get("action", "hold"), SignalAction.HOLD)
            confidence = float(data.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))
            return AISignal(
                action=action,
                confidence=confidence,
                reasoning=data.get("reasoning", "AI分析"),
                risk_level=data.get("risk_level", "medium"),
                suggested_position_pct=float(data.get("suggested_position_pct", 0.1)),
                stop_loss_pct=float(data.get("stop_loss_pct", 0.08)),
                take_profit_pct=float(data.get("take_profit_pct", 0.20)),
            )
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.warning(f"AI响应解析失败({e})，使用规则引擎")
            return self._rule_based_analysis(tech_signals)

    def _rule_based_analysis(self, tech: Dict[str, Any]) -> AISignal:
        """
        基于规则的信号分析（AI不可用时的降级方案）
        使用加权评分模型
        """
        score = tech.get("tech_score", 0.0)
        rsi = tech.get("rsi", 50)
        macd_hist = tech.get("macd_hist", 0)
        vol_ratio = tech.get("volume_ratio", 1.0)
        vol = tech.get("volatility", 0)
        buy_signals = tech.get("tech_buy_signals", 0)
        sell_signals = tech.get("tech_sell_signals", 0)

        reasoning_parts = []

        if rsi < 30:
            score += 0.15
            reasoning_parts.append(f"RSI={rsi:.0f}进入超卖区")
        elif rsi > 70:
            score -= 0.15
            reasoning_parts.append(f"RSI={rsi:.0f}进入超买区")

        if macd_hist > 0 and macd_hist > abs(tech.get("macd_hist_prev", 0)):
            score += 0.1
            reasoning_parts.append("MACD柱体放大向上")
        elif macd_hist < 0:
            score -= 0.1
            reasoning_parts.append("MACD柱体为负")

        if vol_ratio > 2.0 and tech.get("pct_change", 0) > 0:
            score += 0.1
            reasoning_parts.append(f"放量上涨(量比{vol_ratio:.1f})")
        elif vol_ratio > 2.0 and tech.get("pct_change", 0) < 0:
            score -= 0.1
            reasoning_parts.append(f"放量下跌(量比{vol_ratio:.1f})")

        if vol > 0.50:
            score -= 0.05
            reasoning_parts.append(f"年化波动率偏高({vol*100:.1f}%)")

        score = max(-1.0, min(1.0, score))
        confidence = min(0.9, abs(score) * 0.8 + 0.3)

        if score > 0.4 and buy_signals >= 3:
            action = SignalAction.STRONG_BUY
            position = self.config.strategy.position_size_pct * min(confidence / 0.7, 1.0)
            reasoning = f"强烈买入信号(综合得分{score:.2f})：" + "；".join(reasoning_parts)
        elif score > 0.15:
            action = SignalAction.BUY
            position = self.config.strategy.position_size_pct * 0.7 * confidence
            reasoning = f"买入信号(综合得分{score:.2f})：" + "；".join(reasoning_parts)
        elif score < -0.4 and sell_signals >= 3:
            action = SignalAction.STRONG_SELL
            position = 0.0
            reasoning = f"强烈卖出信号(综合得分{score:.2f})：" + "；".join(reasoning_parts)
        elif score < -0.15:
            action = SignalAction.SELL
            position = 0.0
            reasoning = f"卖出信号(综合得分{score:.2f})：" + "；".join(reasoning_parts)
        else:
            action = SignalAction.HOLD
            position = 0.0
            reasoning = f"观望(综合得分{score:.2f})：信号不明确" + ("；" + "；".join(reasoning_parts) if reasoning_parts else "")

        risk_level = "high" if vol > 0.50 or abs(score) < 0.2 else "medium"
        if abs(score) > 0.5 and vol < 0.25:
            risk_level = "low"

        return AISignal(
            action=action,
            confidence=confidence,
            reasoning=reasoning,
            risk_level=risk_level,
            suggested_position_pct=position,
            stop_loss_pct=self.config.strategy.stop_loss_pct,
            take_profit_pct=self.config.strategy.take_profit_pct,
        )

    def combine_signals(self, tech_signals: Dict, ai_signal: AISignal) -> Dict[str, Any]:
        """
        将技术信号与AI信号融合
        tech_weight * tech_score + ai_weight * ai_score = combined_score
        """
        tech_w = self.config.strategy.tech_signal_weight
        ai_w = self.config.strategy.ai_signal_weight

        action_scores = {
            SignalAction.STRONG_BUY: 1.0,
            SignalAction.BUY: 0.5,
            SignalAction.HOLD: 0.0,
            SignalAction.SELL: -0.5,
            SignalAction.STRONG_SELL: -1.0,
        }
        ai_score = action_scores.get(ai_signal.action, 0.0) * ai_signal.confidence
        tech_score = tech_signals.get("tech_score", 0.0)

        combined = tech_w * tech_score + ai_w * ai_score
        combined = max(-1.0, min(1.0, combined))

        if combined > 0.5:
            final_action = SignalAction.STRONG_BUY
        elif combined > 0.2:
            final_action = SignalAction.BUY
        elif combined < -0.5:
            final_action = SignalAction.STRONG_SELL
        elif combined < -0.2:
            final_action = SignalAction.SELL
        else:
            final_action = SignalAction.HOLD

        return {
            "combined_score": combined,
            "tech_score": tech_score,
            "ai_score": ai_score,
            "final_action": final_action,
            "ai_confidence": ai_signal.confidence,
            "ai_reasoning": ai_signal.reasoning,
            "risk_level": ai_signal.risk_level,
            "suggested_position_pct": ai_signal.suggested_position_pct,
            "stop_loss_pct": ai_signal.stop_loss_pct,
            "take_profit_pct": ai_signal.take_profit_pct,
        }
