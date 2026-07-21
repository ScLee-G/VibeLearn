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
        log "错误：git push 失败，检查凭据配置..."
        if [ -n "$GITHUB_TOKEN" ]; then
            log "检测到 GITHUB_TOKEN 环境变量，尝试配置..."
            git config credential.helper store
            echo "https://x-access-token:$GITHUB_TOKEN@github.com" > ~/.git-credentials
            chmod 600 ~/.git-credentials
            log "凭据已配置，重试推送..."
            git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
            if [ $? -eq 0 ]; then
                log "推送成功"
            else
                log "错误：使用 GITHUB_TOKEN 推送仍然失败"
                exit 1
            fi
        elif [ -n "$GH_TOKEN" ]; then
            log "检测到 GH_TOKEN 环境变量，尝试配置..."
            git config credential.helper store
            echo "https://x-access-token:$GH_TOKEN@github.com" > ~/.git-credentials
            chmod 600 ~/.git-credentials
            log "凭据已配置，重试推送..."
            git push "$REMOTE" "$BRANCH" >> "$LOG_FILE" 2>&1
            if [ $? -eq 0 ]; then
                log "推送成功"
            else
                log "错误：使用 GH_TOKEN 推送仍然失败"
                exit 1
            fi
        else
            log "错误：未检测到 GITHUB_TOKEN 或 GH_TOKEN 环境变量"
            log "请手动配置：echo 'https://<username>:<token>@github.com' > ~/.git-credentials"
            exit 1
        fi
    else
        log "推送成功"
    fi
else
    # 5. 没有修改
    log "无本地修改，无需提交"
fi

log "===== 同步完成 ====="
echo ""
