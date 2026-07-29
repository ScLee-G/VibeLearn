#!/bin/bash

# 启动 VibeLearn 每日同步服务（cron 方式）

CRON_SCHEDULE="1 0 * * *"
SYNC_SCRIPT="/workspace/daily_sync.sh"
CRON_LOG="/workspace/sync_cron.log"

echo "启动 VibeLearn 每日同步服务..."

if ! service cron status > /dev/null 2>&1; then
    service cron start
    echo "cron 服务已启动"
else
    echo "cron 服务已在运行"
fi

EXISTS=$(crontab -l 2>/dev/null | grep -F "$SYNC_SCRIPT" || true)
if [ -z "$EXISTS" ]; then
    (crontab -l 2>/dev/null; echo "$CRON_SCHEDULE /bin/bash $SYNC_SCRIPT >> $CRON_LOG 2>&1") | crontab -
    echo "已添加 crontab 定时任务：每天 00:01 执行同步"
else
    echo "crontab 定时任务已存在"
fi

echo ""
echo "当前 crontab 配置："
crontab -l
echo ""
echo "日志文件："
echo "  - 同步日志: /workspace/sync_log.txt"
echo "  - Cron日志: /workspace/sync_cron.log"
