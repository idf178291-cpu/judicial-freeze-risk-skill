#!/bin/bash

# OpenClaw Skill 注册脚本
# 用于将 judicial-freeze-risk-skill 注册到 OpenClaw

set -e

SKILL_NAME="judicial-freeze-risk-skill"
SKILL_PATH="/Users/idf/.openclaw/workspace/skills/judicial-freeze-risk-skill"
OPENCLAW_CONFIG="$HOME/.openclaw/config.yaml"

echo "=========================================="
echo "注册 Skill: $SKILL_NAME"
echo "=========================================="

# 检查 Skill 目录是否存在
if [ ! -d "$SKILL_PATH" ]; then
    echo "❌ Skill 目录不存在: $SKILL_PATH"
    exit 1
fi

echo "✓ Skill 目录存在: $SKILL_PATH"

# 检查必要文件
if [ ! -f "$SKILL_PATH/SKILL.md" ]; then
    echo "❌ SKILL.md 不存在"
    exit 1
fi

if [ ! -f "$SKILL_PATH/agent_service.py" ]; then
    echo "❌ agent_service.py 不存在"
    exit 1
fi

echo "✓ 必要文件检查通过"

# 启动 Skill 服务
echo ""
echo "启动 Skill 服务..."
cd "$SKILL_PATH"

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境并安装依赖
source venv/bin/activate
pip install -q -r requirements.txt

# 启动服务（后台）
echo "启动 Skill 服务 (端口 8000)..."
nohup python agent_service.py > skill.log 2>&1 &
SKILL_PID=$!
echo "✓ Skill 服务已启动，PID: $SKILL_PID"

# 等待服务启动
sleep 2

# 测试服务是否可用
echo ""
echo "测试 Skill 服务..."
if curl -s http://localhost:8000/agent/handle -X POST \
    -H "Content-Type: application/json" \
    -d '{"session_id":"test","action":"start","context":{},"form_data":{"customer_id":"C001","alert_id":"A001"}}' > /dev/null 2>&1; then
    echo "✓ Skill 服务运行正常"
else
    echo "⚠️ Skill 服务可能未完全启动，请手动检查"
fi

echo ""
echo "=========================================="
echo "Skill 注册完成!"
echo "=========================================="
echo ""
echo "服务信息:"
echo "  - Skill 名称: $SKILL_NAME"
echo "  - 服务地址: http://localhost:8000"
echo "  - 日志文件: $SKILL_PATH/skill.log"
echo "  - PID: $SKILL_PID"
echo ""
echo "Java 后端配置:"
echo "  在 application.properties 中添加:"
echo "    agent.service.url=http://localhost:8000"
echo ""
echo "停止服务:"
echo "  kill $SKILL_PID"
echo ""
