#!/bin/bash

# 停止 VibeLearn 每日同步服务（cron 方式）

SYNC_SCRIPT="/workspace/daily_sync.sh"

echo "停止 VibeLearn 每日同步服务..."

crontab -l 2>/dev/null | grep -v -F "$SYNC_SCRIPT" | crontab -
echo "已移除 crontab 定时任务"

if service cron status > /dev/null 2>&1; then
    read -p "是否停止 cron 服务？(y/N): " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        service cron stop
        echo "cron 服务已停止"
    fi
fi

echo ""
echo "当前 crontab 配置："
crontab -l 2>/dev/null || echo "(空)"
