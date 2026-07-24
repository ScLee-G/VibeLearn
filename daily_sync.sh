#!/bin/bash
# VibeLearn 每日自动同步脚本
# 每天 00:01 执行，拉取最新代码并推送到 GitHub

REPO_DIR="/workspace"
REMOTE="origin"
BRANCH="main"
LOG_FILE="/workspace/sync_log.txt"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "===== 开始每日同步 ====="

cd "$REPO_DIR" || { log "错误：无法进入目录 $REPO_DIR"; exit 1; }

if ! git config user.email > /dev/null 2>&1 || ! git config user.name > /dev/null 2>&1; then
    log "配置 Git 用户身份..."
    git config user.email "vibelearn@auto.sync"
    git config user.name "VibeLearn Auto Sync"
fi

REMOTE_URL=$(git remote get-url "$REMOTE" 2>/dev/null)
log "远程仓库: $REMOTE_URL"

log "执行 git pull $REMOTE $BRANCH ..."
git pull "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
if [ $? -ne 0 ]; then
    log "警告：git pull 失败，继续检查本地修改"
fi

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

    PUSH_OK=0

    if [ -n "$GITHUB_TOKEN" ] && [[ "$REMOTE_URL" == https://* ]]; then
        log "使用 GITHUB_TOKEN 进行 HTTPS 推送..."
        TOKEN_URL=$(echo "$REMOTE_URL" | sed "s|https://|https://x-access-token:${GITHUB_TOKEN}@|")
        git push "$TOKEN_URL" "$BRANCH" >> "$LOG_FILE" 2>&1
        if [ $? -eq 0 ]; then
            PUSH_OK=1
            log "推送成功（Token认证）"
        fi
    fi

    if [ $PUSH_OK -eq 0 ]; then
        log "执行 git push $REMOTE $BRANCH ..."
        git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
        if [ $? -eq 0 ]; then
            PUSH_OK=1
            log "推送成功"
        fi
    fi

    if [ $PUSH_OK -eq 0 ]; then
        log "错误：git push 失败，下次同步将重试"
        git reset --soft HEAD~1 >> "$LOG_FILE" 2>&1
        log "已回滚提交以保留更改，便于下次重试"
    fi
else
    log "无本地修改，无需提交"
fi

log "===== 同步完成 ====="
echo ""
