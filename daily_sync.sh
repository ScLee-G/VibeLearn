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

ensure_git_config() {
    if [ -z "$(git config --global user.email)" ]; then
        git config --global user.email "vibelearn@sync.local"
    fi
    if [ -z "$(git config --global user.name)" ]; then
        git config --global user.name "VibeLearn Sync Bot"
    fi
    git config --global safe.directory '*'

    if [ -n "$HTTP_PROXY" ] || [ -n "$http_proxy" ]; then
        PROXY="${HTTP_PROXY:-$http_proxy}"
        git config --global http.proxy "$PROXY"
        git config --global https.proxy "${HTTPS_PROXY:-$https_proxy:-$PROXY}"
        log "已配置 Git 代理"
    fi
}

setup_gh_auth() {
    if command -v gh &>/dev/null; then
        if gh auth status &>/dev/null 2>&1; then
            log "检测到 gh 已认证，使用 gh 配置 git 凭证"
            gh auth setup-git 2>/dev/null || true
            return 0
        fi
    fi
    return 1
}

log "===== 开始每日同步 ====="

cd "$REPO_DIR" || { log "错误：无法进入目录 $REPO_DIR"; exit 1; }

ensure_git_config

setup_gh_auth || log "gh 未认证，将尝试使用默认 git 配置"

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
        log "错误：git commit 失败"
        exit 1
    fi

    log "执行 git push $REMOTE $BRANCH ..."
    if git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1; then
        log "推送成功"
    else
        log "警告：git push 失败（可能需要配置认证）"
    fi
else
    log "无本地修改，无需提交"
fi

log "===== 同步完成 ====="
echo ""
