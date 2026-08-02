#!/bin/bash

LOG_FILE="/workspace/sync.log"
REPO_PATH="/workspace"
SYNC_SCRIPT="/workspace/daily_sync.sh"
PID_FILE="/workspace/sync_daemon.pid"
ENV_FILE="/workspace/.sync_env"

if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
fi

log() {
    echo "[$(date "+%Y-%m-%d %H:%M:%S")] [DAEMON] $1" | tee -a "$LOG_FILE"
}

cleanup() {
    log "守护进程停止"
    rm -f "$PID_FILE"
    exit 0
}
trap cleanup SIGTERM SIGINT

log "守护进程启动 (PID: $$)"
echo $$ > "$PID_FILE"

while true; do
    current_seconds=$(date +%s)
    target_time=$(date -d "00:01" +%s)

    if [ "$target_time" -le "$current_seconds" ]; then
        target_time=$((target_time + 24 * 60 * 60))
    fi

    sleep_seconds=$((target_time - current_seconds))

    log "下次同步将在 $sleep_seconds 秒后执行（约 $((sleep_seconds / 3600)) 小时 $(( (sleep_seconds % 3600) / 60 )) 分钟）"

    sleep "$sleep_seconds"

    log "触发每日同步任务"
    export GITHUB_TOKEN="${GITHUB_TOKEN}"
    bash "$SYNC_SCRIPT"
    SYNC_EXIT=$?
    log "同步任务完成，退出码: $SYNC_EXIT"

    sleep 60
done
