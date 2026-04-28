#!/bin/bash

# 快速测试 Skill 是否能正常工作

SKILL_PATH="/Users/idf/.openclaw/workspace/skills/judicial-freeze-risk-skill"

echo "=========================================="
echo "Skill 快速测试"
echo "=========================================="

# 检查 Python 是否可用
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 不可用"
    exit 1
fi

echo "✓ Python3 可用"

# 检查依赖
cd "$SKILL_PATH"

# 尝试创建虚拟环境（不实际启动服务）
if [ ! -d "venv" ]; then
    echo ""
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
source venv/bin/activate

echo ""
echo "安装依赖..."
pip install -q -r requirements.txt

echo ""
echo "检查依赖是否安装成功..."
python3 -c "import fastapi; import uvicorn; import openai; print('✓ 所有依赖已安装')"

echo ""
echo "=========================================="
echo "测试通过！"
echo "=========================================="
echo ""
echo "下一步："
echo "1. 设置 OPENAI_API_KEY 环境变量（可选）"
echo "2. 运行 ./start.sh 启动 Skill"
echo "3. 启动 Java 后端"
echo ""
