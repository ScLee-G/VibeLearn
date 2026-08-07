#!/bin/bash
# VibeLearn 每日同步守护进程
# 作为 cron 的备份机制，确保即使 cron 未运行也能准时同步

LOG_FILE="/workspace/sync_daemon.log"
REPO_PATH="/workspace"
SYNC_SCRIPT="/workspace/daily_sync.sh"
PID_FILE="/workspace/sync_daemon.pid"
ENV_FILE="/workspace/.sync_env"

log() {
    echo "[$(date "+%Y-%m-%d %H:%M:%S")] [DAEMON] $1" | tee -a "$LOG_FILE"
}

cleanup() {
    log "守护进程停止 (PID: $$)"
    rm -f "$PID_FILE"
    exit 0
}
trap cleanup SIGTERM SIGINT

# 加载环境变量
if [ -f "$ENV_FILE" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +a
    log "已加载环境配置: $ENV_FILE"
else
    log "警告: 未找到环境配置文件 $ENV_FILE"
fi

# 设置 SSH 配置
export GIT_SSH_COMMAND="ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
if [ -n "$SSH_KEY_PATH" ] && [ -f "$SSH_KEY_PATH" ]; then
    export GIT_SSH_COMMAND="ssh -i $SSH_KEY_PATH -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
fi

log "守护进程启动 (PID: $$)"
echo $$ > "$PID_FILE"

# 心跳检测：每 60 秒检查一次时间
LAST_RUN_DATE=""

while true; do
    current_time=$(date "+%Y-%m-%d %H:%M:%S")
    current_seconds=$(date +%s)
    today_001=$(date -d "00:01" "+%Y-%m-%d %s" 2>/dev/null || echo "$(date '+%Y-%m-%d') $(date -d '00:01' +%s)")
    today_str=$(echo "$today_001" | awk '{print $1}')
    target_epoch=$(echo "$today_001" | awk '{print $2}')

    if [ "$target_epoch" -le "$current_seconds" ]; then
        target_epoch=$((target_epoch + 24 * 60 * 60))
    fi

    if [ "$LAST_RUN_DATE" != "$today_str" ] && [ "$current_seconds" -ge "$target_epoch" ]; then
        log "触发每日同步任务 (时间: $current_time)"
        bash "$SYNC_SCRIPT"
        SYNC_EXIT=$?
        log "同步任务完成，退出码: $SYNC_EXIT"
        LAST_RUN_DATE="$today_str"
    fi

    if [ -z "$LAST_RUN_DATE" ] || [ "$LAST_RUN_DATE" != "$today_str" ]; then
        sleep_seconds=$((target_epoch - current_seconds))
        [ "$sleep_seconds" -gt 0 ] && log "下次同步将在 ${sleep_seconds} 秒后执行"
    else
        sleep_seconds=$((24 * 60 * 60))
    fi

    sleep 60 &
    wait $!
done
