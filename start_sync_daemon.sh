#!/bin/bash

DAEMON_SCRIPT="/workspace/sync_daemon.sh"
PID_FILE="/workspace/sync_daemon.pid"
LOG_FILE="/workspace/sync.log"

echo "启动 VibeLearn 每日同步服务..."

if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE" 2>/dev/null)
    if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
        echo "服务已在运行 (PID: $OLD_PID)"
        exit 0
    else
        echo "清理旧的 PID 文件"
        rm -f "$PID_FILE"
    fi
fi

chmod +x "$DAEMON_SCRIPT"

nohup bash "$DAEMON_SCRIPT" >> "$LOG_FILE" 2>&1 &
NEW_PID=$!

sleep 1
if kill -0 "$NEW_PID" 2>/dev/null; then
    echo "服务启动成功 (PID: $NEW_PID)"
    echo ""
    echo "日志文件: $LOG_FILE"
    echo "同步日志: /workspace/sync_log.txt"
    echo "PID 文件: $PID_FILE"
    echo ""
    echo "停止服务: bash /workspace/stop_sync_daemon.sh"
else
    echo "错误：服务启动失败"
    echo "请检查日志: $LOG_FILE"
    exit 1
fi
