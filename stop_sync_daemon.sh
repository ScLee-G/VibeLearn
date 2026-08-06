#!/bin/bash

# 停止 VibeLearn 每日同步服务
# 同时移除 cron 和 systemd timer 配置

SYNC_SCRIPT="/workspace/daily_sync.sh"
SYSTEMD_SYSTEM_DIR="/etc/systemd/system"

echo "========================================="
echo "  VibeLearn 每日同步服务 - 停止"
echo "========================================="
echo ""

# ===== 移除 cron 任务 =====
echo "[1/2] 移除 cron 定时任务..."
CRON_BEFORE=$(crontab -l 2>/dev/null | grep -c -F "$SYNC_SCRIPT" || echo 0)
crontab -l 2>/dev/null | grep -v -F "$SYNC_SCRIPT" | crontab -
CRON_AFTER=$(crontab -l 2>/dev/null | grep -c -F "$SYNC_SCRIPT" || echo 0)

if [ "$CRON_BEFORE" -gt 0 ] && [ "$CRON_AFTER" -eq 0 ]; then
    echo "  - 已移除 crontab 任务"
else
    echo "  - crontab 中无相关任务（已跳过）"
fi

# ===== 停止并禁用 systemd timer =====
echo ""
echo "[2/2] 停止 systemd timer..."
if command -v systemctl > /dev/null 2>&1; then
    systemctl stop vibelearn-daily-sync.timer 2>/dev/null || true
    systemctl disable vibelearn-daily-sync.timer 2>/dev/null || true
    rm -f "$SYSTEMD_SYSTEM_DIR/vibelearn-daily-sync.service"
    rm -f "$SYSTEMD_SYSTEM_DIR/vibelearn-daily-sync.timer"
    systemctl daemon-reload 2>/dev/null || true
    echo "  - systemd timer 已停止并移除"
else
    echo "  - 跳过: systemctl 不可用"
fi

echo ""
echo "========================================="
echo "  当前状态"
echo "========================================="
echo "  crontab 列表:"
crontab -l 2>/dev/null || echo "  (空)"
echo ""
echo "  如需重新启用: bash /workspace/start_sync_daemon.sh"
echo "========================================="
