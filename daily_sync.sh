#!/bin/bash

GIT="/usr/bin/git"
LOG_FILE="/workspace/sync.log"
REPO_PATH="/workspace"
BRANCH="main"
REMOTE="origin"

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

if ! $GIT rev-parse --verify HEAD >/dev/null 2>&1; then
    log "ERROR: 仓库没有初始提交，无法同步"
    log "========== 同步完成 =========="
    exit 1
fi

log "执行 git pull $REMOTE $BRANCH ..."
pull_output=$($GIT pull "$REMOTE" "$BRANCH" 2>&1)
pull_exit=$?
echo "$pull_output" | tee -a "$LOG_FILE"

if [ $pull_exit -eq 0 ]; then
    log "代码拉取成功"
else
    log "WARNING: git pull 失败（退出码: $pull_exit），继续检查本地状态"
fi

needs_push=false

log "检查本地工作区修改..."
git_status=$($GIT status --porcelain)

if [ -n "$git_status" ]; then
    log "检测到本地工作区修改，准备提交..."
    echo "$git_status" | tee -a "$LOG_FILE"

    log "执行 git add ."
    if ! $GIT add . 2>&1 | tee -a "$LOG_FILE"; then
        log "ERROR: git add 失败"
        log "========== 同步完成 =========="
        exit 1
    fi

    commit_msg="Daily sync: $(date "+%Y-%m-%d %H:%M")"

    log "执行 git commit -m \"$commit_msg\""
    if $GIT commit -m "$commit_msg" 2>&1 | tee -a "$LOG_FILE"; then
        log "本地提交成功"
        needs_push=true
    else
        log "WARNING: git commit 失败（可能没有实际更改）"
    fi
else
    log "工作区干净，无本地修改"
fi

log "检查是否存在未推送的本地提交..."
if $GIT rev-parse --verify "$REMOTE/$BRANCH" >/dev/null 2>&1; then
    ahead_count=$($GIT rev-list --count "$REMOTE/$BRANCH..$BRANCH" 2>/dev/null || echo "0")
    log "本地领先远程 $ahead_count 个提交"
    if [ "$ahead_count" -gt 0 ]; then
        needs_push=true
    fi
else
    log "WARNING: 远程分支 $REMOTE/$BRANCH 不存在，将尝试首次推送"
    needs_push=true
fi

if [ "$needs_push" = false ]; then
    log "无需推送，本地与远程已同步"
    log "========== 同步完成 =========="
    exit 0
fi

log "执行 git push $REMOTE $BRANCH ..."
if $GIT push "$REMOTE" "$BRANCH" 2>&1 | tee -a "$LOG_FILE"; then
    log "推送成功"
else
    log "ERROR: git push 失败"
    log "========== 同步完成 =========="
    exit 1
fi

log "========== 同步完成 =========="
exit 0