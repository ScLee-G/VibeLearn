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

log "守护进程启动"
echo $$ > "$PID_FILE"

while true; do
    current_seconds=$(date +%s)
    target_time=$(date -d "00:01" +%s)

    if [ "$target_time" -le "$current_seconds" ]; then
        target_time=$((target_time + 24 * 60 * 60))
    fi

    sleep_seconds=$((target_time - current_seconds))

    log "下次同步将在 $sleep_seconds 秒后执行"
    sleep "$sleep_seconds"

    log "触发每日同步任务"
    bash "$SYNC_SCRIPT"

    sleep 60
done
