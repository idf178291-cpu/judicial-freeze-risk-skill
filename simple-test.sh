#!/bin/bash

# 简单测试 - 不依赖虚拟环境

echo "=========================================="
echo "检查系统 Python 环境"
echo "=========================================="

PYTHON_CMD=""

# 尝试找到可用的 Python
if command -v python3 &> /dev/null; then
    PYTHON_CMD="python3"
elif command -v python &> /dev/null; then
    PYTHON_CMD="python"
fi

if [ -z "$PYTHON_CMD" ]; then
    echo "❌ 找不到 Python"
    exit 1
fi

echo "✓ Python: $PYTHON_CMD"
$PYTHON_CMD --version

echo ""
echo "检查已安装的包..."
$PYTHON_CMD -c "
try:
    import fastapi
    print('✓ fastapi:', fastapi.__version__)
except ImportError:
    print('✗ fastapi not installed')

try:
    import uvicorn
    print('✓ uvicorn:', uvicorn.__version__)
except ImportError:
    print('✗ uvicorn not installed')

try:
    import openai
    print('✓ openai:', openai.__version__)
except ImportError:
    print('✗ openai not installed')
"

echo ""
echo "=========================================="
echo "安装建议"
echo "=========================================="
echo "如果缺少包，请运行："
echo "  $PYTHON_CMD -m pip install fastapi uvicorn openai python-dotenv"
echo ""
echo "或者使用现有环境（如 risk-agent-example 中的 venv）"
echo ""
