#!/bin/bash
# VibeLearn 每日自动同步脚本
# 每天 00:01 执行，拉取最新代码并推送到 GitHub

set -o pipefail

REPO_DIR="/workspace"
REMOTE="origin"
BRANCH="main"
LOG_FILE="/workspace/sync_log.txt"

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"
export HOME="/root"
export LANG="C.UTF-8"

if [ -f /etc/environment ]; then
    set -a
    source /etc/environment
    set +a
fi

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "===== 开始每日同步 ====="

cd "$REPO_DIR" || { log "错误：无法进入目录 $REPO_DIR"; exit 1; }

git config user.name "VibeLearn Bot"
git config user.email "bot@vibelearn.local"

log "执行 git pull $REMOTE $BRANCH ..."
if ! git pull "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1; then
    log "警告：git pull 失败，继续检查本地修改"
fi

if [ -n "$(git status --porcelain)" ]; then
    log "检测到本地修改，开始提交..."

    if ! git add . >> "$LOG_FILE" 2>&1; then
        log "错误：git add 失败"
        exit 1
    fi

    COMMIT_MSG="Daily sync: $(date '+%Y-%m-%d %H:%M')"
    if ! git commit -m "$COMMIT_MSG" >> "$LOG_FILE" 2>&1; then
        log "错误：git commit 失败"
        exit 1
    fi
    log "提交成功：$COMMIT_MSG"

    log "执行 git push $REMOTE $BRANCH ..."
    if ! git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1; then
        log "错误：git push 失败，请检查 GitHub 认证配置"
        exit 1
    fi
    log "推送成功"
else
    log "无本地修改，无需提交"
fi

log "===== 同步完成 ====="
echo ""
