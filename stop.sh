#!/bin/bash

# OpenClaw Skill 停止脚本

SKILL_NAME="judicial-freeze-risk-skill"
SKILL_PATH="/Users/idf/.openclaw/workspace/skills/judicial-freeze-risk-skill"
PID_FILE="$SKILL_PATH/skill.pid"

echo "=========================================="
echo "停止 Skill: $SKILL_NAME"
echo "=========================================="

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo "停止服务 (PID: $PID)..."
        kill "$PID"
        rm "$PID_FILE"
        echo "✓ 服务已停止"
    else
        echo "服务未在运行"
        rm "$PID_FILE"
    fi
else
    echo "未找到 PID 文件，尝试查找进程..."
    PID=$(pgrep -f "agent_service.py" || true)
    if [ -n "$PID" ]; then
        echo "找到进程 (PID: $PID)，正在停止..."
        kill "$PID"
        echo "✓ 服务已停止"
    else
        echo "服务未在运行"
    fi
fi
