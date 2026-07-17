#!/bin/bash

# VibeLearn 自动同步脚本
# 每天凌晨自动拉取并推送代码到GitHub

WORK_DIR="/workspace"
LOG_FILE="/workspace/sync_log.txt"
DATE_FORMAT=$(date '+%Y-%m-%d %H:%M')

# GitHub Token认证（如果使用Token认证，取消下面注释并填入Token）
# GITHUB_TOKEN="your_personal_access_token_here"

# 记录日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

log "========== 开始自动同步 =========="

# 进入工作目录
cd "$WORK_DIR" || {
    log "错误: 无法进入目录 $WORK_DIR"
    exit 1
}

# 检查是否配置了Git用户信息
if [ -z "$(git config user.name)" ] || [ -z "$(git config user.email)" ]; then
    log "配置Git用户信息..."
    git config user.name "VibeLearn Bot"
    git config user.email "vibelearn-bot@example.com"
fi

# 拉取最新代码
log "执行: git pull origin main"
git pull origin main >> "$LOG_FILE" 2>&1

# 检查本地修改
STATUS=$(git status --porcelain)

if [ -n "$STATUS" ]; then
    log "检测到本地修改，开始提交..."

    # 暂存所有更改
    git add .
    log "执行: git add ."

    # 生成提交信息并提交
    COMMIT_MSG="Daily sync: $DATE_FORMAT"
    git commit -m "$COMMIT_MSG" >> "$LOG_FILE" 2>&1
    log "执行: git commit -m \"$COMMIT_MSG\""

    # 推送到远程（尝试多种方式）
    log "执行: git push origin main"

    # 方式1: 使用SSH（如果已配置）
    if [ -f ~/.ssh/id_rsa ] || [ -f ~/.ssh/id_ed25519 ]; then
        # 切换到SSH URL
        git remote set-url origin git@github.com:ScLee-G/VibeLearn.git
        git push origin main >> "$LOG_FILE" 2>&1
        PUSH_RESULT=$?
    # 方式2: 使用Token（如果设置了环境变量）
    elif [ -n "$GITHUB_TOKEN" ]; then
        git remote set-url origin https://$GITHUB_TOKEN@github.com/ScLee-G/VibeLearn.git
        git push origin main >> "$LOG_FILE" 2>&1
        PUSH_RESULT=$?
    # 方式3: 使用已存储的凭证
    else
        git push origin main >> "$LOG_FILE" 2>&1
        PUSH_RESULT=$?
    fi

    if [ $PUSH_RESULT -eq 0 ]; then
        log "同步完成，已推送修改到远程仓库"
    else
        log "错误: 推送失败，请检查认证配置"
        log "提示: 请配置SSH密钥或Personal Access Token"
    fi
else
    log "没有本地修改，无需提交"
fi

log "========== 自动同步结束 =========="
log ""