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

# 1. 进入工作目录
cd "$REPO_DIR" || { log "错误：无法进入目录 $REPO_DIR"; exit 1; }

# 2. 拉取最新代码
log "执行 git pull $REMOTE $BRANCH ..."
git pull "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
if [ $? -ne 0 ]; then
    log "警告：git pull 失败，继续检查本地修改"
fi

# 3. 检查是否有本地修改
if [ -n "$(git status --porcelain)" ]; then
    # 4. 有修改，执行提交和推送
    log "检测到本地修改，开始提交..."

    git add . >> "$LOG_FILE" 2>&1

    COMMIT_MSG="Daily sync: $(date '+%Y-%m-%d %H:%M')"
    git commit -m "$COMMIT_MSG" >> "$LOG_FILE" 2>&1
    if [ $? -ne 0 ]; then
        log "错误：git commit 失败"
        exit 1
    fi
    log "提交成功：$COMMIT_MSG"

    log "执行 git push $REMOTE $BRANCH ..."
    git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
    if [ $? -ne 0 ]; then
        log "错误：git push 失败"
        exit 1
    fi
    log "推送成功"
else
    # 5. 没有修改
    log "无本地修改，无需提交"
fi

log "===== 同步完成 ====="
echo ""
