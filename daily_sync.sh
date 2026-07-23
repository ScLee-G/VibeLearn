#!/bin/bash
# VibeLearn 每日自动同步脚本
# 每天 00:01 执行，拉取最新代码并推送到 GitHub

REPO_DIR="/workspace"
REMOTE="origin"
BRANCH="main"
LOG_FILE="/workspace/sync_log.txt"
ENV_FILE="/workspace/.sync_env"
GITHUB_TOKEN="${GITHUB_TOKEN:-}"
ORIG_REMOTE_URL=""

if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
fi

mkdir -p "$(dirname "$LOG_FILE")"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

cleanup() {
    if [ -n "$ORIG_REMOTE_URL" ]; then
        git -C "$REPO_DIR" remote set-url "$REMOTE" "$ORIG_REMOTE_URL" 2>/dev/null || true
    fi
}
trap cleanup EXIT

log "===== 开始每日同步 ====="

cd "$REPO_DIR" || { log "错误：无法进入目录 $REPO_DIR"; exit 1; }

if [ -n "$GITHUB_TOKEN" ]; then
    ORIG_REMOTE_URL=$(git remote get-url "$REMOTE")
    if echo "$ORIG_REMOTE_URL" | grep -q "^https://"; then
        AUTH_URL=$(echo "$ORIG_REMOTE_URL" | sed "s|https://|https://x-access-token:${GITHUB_TOKEN}@|")
        git remote set-url "$REMOTE" "$AUTH_URL"
        log "已配置 GitHub Token 认证"
    fi
fi

log "执行 git pull $REMOTE $BRANCH ..."
if ! git pull "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1; then
    log "警告：git pull 失败，继续检查本地修改"
fi

if [ -n "$(git status --porcelain)" ]; then
    log "检测到本地修改，开始提交..."

    git add -A >> "$LOG_FILE" 2>&1

    COMMIT_MSG="Daily sync: $(date '+%Y-%m-%d %H:%M')"
    if git commit -m "$COMMIT_MSG" >> "$LOG_FILE" 2>&1; then
        log "提交成功：$COMMIT_MSG"
    else
        log "警告：git commit 失败（可能没有可提交的内容）"
        log "===== 同步完成 ====="
        echo ""
        exit 0
    fi

    log "执行 git push $REMOTE $BRANCH ..."
    if git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1; then
        log "推送成功"
    else
        log "错误：git push 失败"
        exit 1
    fi
else
    log "无本地修改，无需提交"
fi

log "===== 同步完成 ====="
echo ""
