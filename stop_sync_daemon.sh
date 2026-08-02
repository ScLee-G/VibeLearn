#!/bin/bash

PID_FILE="/workspace/sync_daemon.pid"

echo "停止 VibeLearn 每日同步服务..."

if [ ! -f "$PID_FILE" ]; then
    echo "未找到 PID 文件，服务可能未运行"
    exit 0
fi

PID=$(cat "$PID_FILE" 2>/dev/null)

if [ -z "$PID" ]; then
    echo "PID 文件为空"
    rm -f "$PID_FILE"
    exit 0
fi

if kill -0 "$PID" 2>/dev/null; then
    kill "$PID"
    sleep 1
    if kill -0 "$PID" 2>/dev/null; then
        echo "强制停止进程 $PID"
        kill -9 "$PID"
    fi
    echo "服务已停止 (PID: $PID)"
else
    echo "进程 $PID 不存在"
fi

rm -f "$PID_FILE"
echo "已清理 PID 文件"
