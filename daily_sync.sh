#!/bin/bash
# VibeLearn 每日自动同步脚本
# 每天 00:01 执行，拉取最新代码并推送到 GitHub

REPO_DIR="/workspace"
REMOTE="origin"
BRANCH="main"
LOG_FILE="/workspace/sync_log.txt"
GIT_USER_NAME="${GIT_USER_NAME:-VibeLearn Sync Bot}"
GIT_USER_EMAIL="${GIT_USER_EMAIL:-sync@vibelearn.local}"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "===== 开始每日同步 ====="

cd "$REPO_DIR" || { log "错误：无法进入目录 $REPO_DIR"; exit 1; }

git config user.name "$GIT_USER_NAME"
git config user.email "$GIT_USER_EMAIL"

if [ -n "$GITHUB_TOKEN" ]; then
    REMOTE_URL=$(git remote get-url "$REMOTE")
    if [[ "$REMOTE_URL" == https://* ]]; then
        AUTH_URL=$(echo "$REMOTE_URL" | sed "s|https://|https://x-access-token:${GITHUB_TOKEN}@|")
        git remote set-url "$REMOTE" "$AUTH_URL"
        log "已配置 GitHub Token 认证"
    fi
fi

log "执行 git pull $REMOTE $BRANCH ..."
git pull "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
if [ $? -ne 0 ]; then
    log "警告：git pull 失败，继续检查本地修改"
fi

NEEDS_PUSH=false

if [ -n "$(git status --porcelain)" ]; then
    log "检测到本地修改，开始提交..."

    git add . >> "$LOG_FILE" 2>&1

    COMMIT_MSG="Daily sync: $(date '+%Y-%m-%d %H:%M')"
    git commit -m "$COMMIT_MSG" >> "$LOG_FILE" 2>&1
    if [ $? -ne 0 ]; then
        log "错误：git commit 失败"
        exit 1
    fi
    log "提交成功：$COMMIT_MSG"
    NEEDS_PUSH=true
else
    log "无本地修改，无需提交"
fi

AHEAD=$(git rev-list --count "$REMOTE/$BRANCH"..HEAD 2>/dev/null || echo "0")
if [ "$AHEAD" -gt 0 ] || [ "$NEEDS_PUSH" = true ]; then
    log "检测到 $AHEAD 个未推送的提交，执行 git push $REMOTE $BRANCH ..."
    git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
    if [ $? -ne 0 ]; then
        log "错误：git push 失败"
        exit 1
    fi
    log "推送成功"
else
    log "无未推送的提交"
fi

log "===== 同步完成 ====="
echo ""
