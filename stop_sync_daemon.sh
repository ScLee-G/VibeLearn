#!/bin/bash

# 停止 VibeLearn 每日同步服务
# 同时移除 cron 和 systemd timer 配置

SYNC_SCRIPT="/workspace/daily_sync.sh"
SYSTEMD_SYSTEM_DIR="/etc/systemd/system"
CRON_D_FILE="/etc/cron.d/vibelearn-daily-sync"

echo "========================================="
echo "  VibeLearn 每日同步服务 - 停止"
echo "========================================="
echo ""

# ===== 移除 cron 任务 =====
echo "[1/2] 移除 cron 定时任务..."

# 方式 A: 用户级 crontab
if command -v crontab > /dev/null 2>&1; then
    CRON_BEFORE=$(crontab -l 2>/dev/null | grep -c -F "$SYNC_SCRIPT" || echo 0)
    crontab -l 2>/dev/null | grep -v -F "$SYNC_SCRIPT" | crontab -
    CRON_AFTER=$(crontab -l 2>/dev/null | grep -c -F "$SYNC_SCRIPT" || echo 0)
    if [ "$CRON_BEFORE" -gt 0 ] && [ "$CRON_AFTER" -eq 0 ]; then
        echo "  - 已移除 crontab 任务"
    else
        echo "  - crontab 中无相关任务（已跳过）"
    fi
else
    echo "  - 跳过: crontab 命令不可用"
fi

# 方式 B: 系统级 /etc/cron.d
if [ -f "$CRON_D_FILE" ]; then
    rm -f "$CRON_D_FILE"
    echo "  - 已移除系统级 cron 配置: $CRON_D_FILE"
else
    echo "  - 无系统级 cron 配置文件（已跳过）"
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
