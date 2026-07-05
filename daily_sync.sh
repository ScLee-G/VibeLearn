#!/bin/bash

GIT="/usr/bin/git"
LOG_FILE="/workspace/sync.log"
REPO_PATH="/workspace"

log() {
    echo "[$(date "+%Y-%m-%d %H:%M:%S")] $1" | tee -a "$LOG_FILE"
}

cd "$REPO_PATH" || {
    log "ERROR: 无法进入仓库目录 $REPO_PATH"
    exit 1
}

log "========== 开始每日同步 =========="
log "仓库路径: $REPO_PATH"

$GIT config user.email "ci-auto-sync@vibelearn.local"
$GIT config user.name "VibeLearn Auto Sync"
log "Git用户已配置: $($GIT config user.name) <$($GIT config user.email)>"

log "执行 git pull origin main..."
if $GIT pull origin main 2>&1 | tee -a "$LOG_FILE"; then
    log "代码拉取成功"
else
    log "WARNING: git pull 失败或没有远程更新"
fi

log "检查本地修改状态..."
git_status=$($GIT status --porcelain)

if [ -z "$git_status" ]; then
    log "没有本地修改，无需推送"
    log "========== 同步完成 =========="
    exit 0
fi

log "检测到本地修改，准备提交..."

log "执行 git add ."
if ! $GIT add . 2>&1 | tee -a "$LOG_FILE"; then
    log "ERROR: git add 失败"
    exit 1
fi

commit_msg="Daily sync: $(date "+%Y-%m-%d %H:%M")"

log "执行 git commit -m \"$commit_msg\""
if $GIT commit -m "$commit_msg" 2>&1 | tee -a "$LOG_FILE"; then
    log "提交成功"
else
    log "WARNING: git commit 失败（可能是没有实际更改）"
    log "========== 同步完成 =========="
    exit 0
fi

log "执行 git push origin main"
if $GIT push origin main 2>&1 | tee -a "$LOG_FILE"; then
    log "推送成功"
else
    log "ERROR: git push 失败"
    exit 1
fi

log "========== 同步完成 =========="
exit 0