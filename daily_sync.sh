#!/bin/bash
# VibeLearn 每日自动同步脚本
# 每天 00:01 执行，拉取最新代码并推送到 GitHub
set -o pipefail

REPO_DIR="/workspace"
REMOTE="origin"
BRANCH="main"
LOG_DIR="/workspace"
LOG_FILE="${LOG_DIR}/sync_log.txt"
MAX_LOG_LINES=10000
ENV_FILE="${REPO_DIR}/.sync_env"

mkdir -p "$LOG_DIR"

# 从 .sync_env 文件加载环境变量（如 GITHUB_TOKEN、SSH_KEY_PATH）
if [ -f "$ENV_FILE" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +a
fi

timestamp() {
    date '+%Y-%m-%d %H:%M:%S'
}

log() {
    local level="$1"
    shift
    echo "[$(timestamp)] [${level}] $*" | tee -a "$LOG_FILE"
}

rotate_log() {
    if [ -f "$LOG_FILE" ] && [ "$(wc -l < "$LOG_FILE")" -gt "$MAX_LOG_LINES" ]; then
        tail -n $((MAX_LOG_LINES / 2)) "$LOG_FILE" > "${LOG_FILE}.tmp"
        mv "${LOG_FILE}.tmp" "$LOG_FILE"
        log "INFO" "日志已轮换（保留最近 $((MAX_LOG_LINES / 2)) 行）"
    fi
}

rotate_log

log "INFO" "===== 开始每日同步任务 ====="

cd "$REPO_DIR" || { log "ERROR" "无法进入目录 $REPO_DIR"; exit 1; }
log "INFO" "工作目录: $(pwd)"

git config user.name "VibeLearn Sync Bot"
git config user.email "sync@vibelearn.local"
git config core.sshCommand "ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"

REMOTE_URL=$(git remote get-url "$REMOTE" 2>/dev/null)
if [ -z "$REMOTE_URL" ]; then
    log "ERROR" "未找到远程仓库 $REMOTE"
    exit 1
fi
log "INFO" "远程仓库: $REMOTE_URL"
log "INFO" "当前分支: $(git rev-parse --abbrev-ref HEAD)"

ORIGINAL_REMOTE_URL="$REMOTE_URL"
AUTH_CONFIGURED=false

if [ -n "$GITHUB_TOKEN" ] && [[ "$REMOTE_URL" == https://* ]]; then
    AUTH_URL=$(echo "$REMOTE_URL" | sed "s|https://|https://x-access-token:${GITHUB_TOKEN}@|")
    git remote set-url "$REMOTE" "$AUTH_URL"
    AUTH_CONFIGURED=true
    log "INFO" "已配置 GitHub Token 认证（HTTPS）"
elif [[ "$REMOTE_URL" == git@* ]]; then
    log "INFO" "使用 SSH 协议推送（依赖本地 SSH 密钥配置）"
    if [ -n "$SSH_KEY_PATH" ] && [ -f "$SSH_KEY_PATH" ]; then
        git config core.sshCommand "ssh -i $SSH_KEY_PATH -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
        log "INFO" "使用指定 SSH 密钥: $SSH_KEY_PATH"
    fi
fi

log "INFO" "步骤 1/4: 执行 git pull $REMOTE $BRANCH"
PULL_OUTPUT=$(git pull "$REMOTE" "$BRANCH" 2>&1)
PULL_EXIT=$?
echo "$PULL_OUTPUT" >> "$LOG_FILE"
if [ $PULL_EXIT -ne 0 ]; then
    log "WARN" "git pull 失败（退出码: $PULL_EXIT），继续检查本地修改"
    log "WARN" "pull 输出: $PULL_OUTPUT"
else
    if echo "$PULL_OUTPUT" | grep -q "Already up to date\|已经是最新"; then
        log "INFO" "拉取完成：远程无新提交"
    else
        log "INFO" "拉取完成：已合并远程更新"
    fi
fi

log "INFO" "步骤 2/4: 检查本地修改状态"
STATUS_PORCELAIN=$(git status --porcelain)
STATUS_COUNT=$(echo -n "$STATUS_PORCELAIN" | grep -c '^' || true)

if [ -n "$STATUS_PORCELAIN" ]; then
    log "INFO" "检测到 $STATUS_COUNT 项本地变更："
    echo "$STATUS_PORCELAIN" | while read -r line; do
        log "INFO" "  $line"
    done

    log "INFO" "步骤 3/4: 暂存并提交变更"
    git add -A >> "$LOG_FILE" 2>&1
    ADD_EXIT=$?
    if [ $ADD_EXIT -ne 0 ]; then
        log "ERROR" "git add 失败（退出码: $ADD_EXIT）"
        $AUTH_CONFIGURED && git remote set-url "$REMOTE" "$ORIGINAL_REMOTE_URL"
        exit 1
    fi

    COMMIT_MSG="Daily sync: $(date '+%Y-%m-%d %H:%M')"
    COMMIT_OUTPUT=$(git commit -m "$COMMIT_MSG" 2>&1)
    COMMIT_EXIT=$?
    echo "$COMMIT_OUTPUT" >> "$LOG_FILE"
    if [ $COMMIT_EXIT -ne 0 ]; then
        if echo "$COMMIT_OUTPUT" | grep -q "nothing to commit\|没有什么可以提交"; then
            log "WARN" "提交时无实际变更（可能是行尾符或权限变化）"
        else
            log "ERROR" "git commit 失败（退出码: $COMMIT_EXIT）"
            $AUTH_CONFIGURED && git remote set-url "$REMOTE" "$ORIGINAL_REMOTE_URL"
            exit 1
        fi
    else
        COMMIT_HASH=$(git rev-parse --short HEAD 2>/dev/null || echo "N/A")
        log "INFO" "提交成功: $COMMIT_MSG (commit: $COMMIT_HASH)"
    fi

    log "INFO" "步骤 4/4: 推送到远程仓库"
    PUSH_OUTPUT=$(git push "$REMOTE" "$BRANCH" 2>&1)
    PUSH_EXIT=$?
    echo "$PUSH_OUTPUT" >> "$LOG_FILE"
    if [ $PUSH_EXIT -ne 0 ]; then
        log "ERROR" "git push 失败（退出码: $PUSH_EXIT）"
        log "ERROR" "请检查: 1) GITHUB_TOKEN 或 SSH 密钥是否正确 2) 是否有推送权限 3) 是否需要先处理非 fast-forward"
        log "ERROR" "push 输出: $PUSH_OUTPUT"
        $AUTH_CONFIGURED && git remote set-url "$REMOTE" "$ORIGINAL_REMOTE_URL"
        exit 1
    fi
    log "INFO" "推送成功到 $REMOTE/$BRANCH"

    $AUTH_CONFIGURED && git remote set-url "$REMOTE" "$ORIGINAL_REMOTE_URL"
else
    log "INFO" "步骤 3/4: 无本地修改，跳过提交"
    log "INFO" "步骤 4/4: 无新提交，跳过推送"
fi

log "INFO" "最终仓库状态:"
git status --short --branch >> "$LOG_FILE" 2>&1

log "INFO" "===== 每日同步任务完成 ====="
echo "" >> "$LOG_FILE"
exit 0
