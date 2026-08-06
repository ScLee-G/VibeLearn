#!/bin/bash
set -e

# 启动 VibeLearn 每日同步服务
# 同时启用 cron 和 systemd timer 双重保障

CRON_SCHEDULE="1 0 * * *"
SYNC_SCRIPT="/workspace/daily_sync.sh"
CRON_LOG="/workspace/sync_cron.log"
SYSTEMD_SYSTEM_DIR="/etc/systemd/system"

chmod +x "$SYNC_SCRIPT"

echo "========================================="
echo "  VibeLearn 每日同步服务 - 启动"
echo "========================================="
echo ""

# ===== cron 方式 =====
echo "[1/3] 配置 cron 定时任务..."
if ! service cron status > /dev/null 2>&1; then
    service cron start 2>/dev/null || true
    echo "  - cron 服务已启动"
else
    echo "  - cron 服务已在运行"
fi

EXISTS=$(crontab -l 2>/dev/null | grep -F "$SYNC_SCRIPT" || true)
if [ -z "$EXISTS" ]; then
    (crontab -l 2>/dev/null; echo "$CRON_SCHEDULE /bin/bash $SYNC_SCRIPT >> $CRON_LOG 2>&1") | crontab -
    echo "  - 已添加 crontab: 每天 00:01 执行"
else
    echo "  - crontab 任务已存在"
fi

# ===== systemd timer 方式 =====
echo ""
echo "[2/3] 配置 systemd timer..."
if command -v systemctl > /dev/null 2>&1; then
    cp -f /workspace/vibelearn-daily-sync.service "$SYSTEMD_SYSTEM_DIR/"
    cp -f /workspace/vibelearn-daily-sync.timer "$SYSTEMD_SYSTEM_DIR/"

    systemctl daemon-reload 2>/dev/null || true
    systemctl enable vibelearn-daily-sync.timer 2>/dev/null || true
    systemctl start vibelearn-daily-sync.timer 2>/dev/null || true

    if systemctl is-active --quiet vibelearn-daily-sync.timer 2>/dev/null; then
        echo "  - systemd timer 已启动并启用"
        NEXT_RUN=$(systemctl list-timers vibelearn-daily-sync.timer --no-legend 2>/dev/null | awk '{print $1, $2}')
        [ -n "$NEXT_RUN" ] && echo "  - 下次执行时间: $NEXT_RUN"
    else
        echo "  - systemd timer 配置完成（若在容器中可能需手动启动）"
    fi
else
    echo "  - 跳过: systemctl 不可用"
fi

# ===== 开启机器自启 =====
echo ""
echo "[3/3] 配置开机自启..."
if command -v systemctl > /dev/null 2>&1; then
    systemctl enable cron.service 2>/dev/null || true
    echo "  - cron 开机自启已启用"
fi
echo "  - 完成"

echo ""
echo "========================================="
echo "  配置汇总"
echo "========================================="
echo "  同步脚本   : $SYNC_SCRIPT"
echo "  执行时间   : 每天 00:01"
echo "  同步日志   : /workspace/sync_log.txt"
echo "  Cron日志   : $CRON_LOG"
echo ""
echo "  手动执行   : bash $SYNC_SCRIPT"
echo "  查看状态   : crontab -l"
echo "  停止服务   : bash /workspace/stop_sync_daemon.sh"
echo "========================================="
