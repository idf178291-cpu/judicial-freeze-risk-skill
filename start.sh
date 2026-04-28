#!/bin/bash

# 司法冻结预警核查技能 - 一键启动脚本
# 功能：自动启动后端服务并打开测试页面

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$SCRIPT_DIR"
VENV_DIR="$SKILL_DIR/venv"

# 端口配置
BACKEND_PORT=8000
FRONTEND_PORT=8080

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  司法冻结预警核查技能 - 启动脚本${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# 检查 Python 环境
echo -e "${YELLOW}[1/5] 检查 Python 环境...${NC}"
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}错误: 未找到 python3，请先安装 Python 3${NC}"
    exit 1
fi
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo -e "${GREEN}✓ Python 版本: $PYTHON_VERSION${NC}"

# 检查虚拟环境
echo -e "${YELLOW}[2/5] 检查虚拟环境...${NC}"
if [ ! -d "$VENV_DIR" ]; then
    echo -e "${YELLOW}虚拟环境不存在，正在创建...${NC}"
    python3 -m venv "$VENV_DIR"
    echo -e "${GREEN}✓ 虚拟环境创建完成${NC}"
else
    echo -e "${GREEN}✓ 虚拟环境已存在${NC}"
fi

# 激活虚拟环境
echo -e "${YELLOW}[3/5] 激活虚拟环境...${NC}"
source "$VENV_DIR/bin/activate"
echo -e "${GREEN}✓ 虚拟环境已激活${NC}"

# 检查并安装依赖
echo -e "${YELLOW}[4/5] 检查依赖...${NC}"
REQUIRED_PACKAGES="fastapi uvicorn pydantic requests"
MISSING_PACKAGES=""

for package in $REQUIRED_PACKAGES; do
    if ! python3 -c "import $package" 2>/dev/null; then
        MISSING_PACKAGES="$MISSING_PACKAGES $package"
    fi
done

if [ -n "$MISSING_PACKAGES" ]; then
    echo -e "${YELLOW}缺少依赖包:$MISSING_PACKAGES，正在安装...${NC}"
    pip install $MISSING_PACKAGES
    echo -e "${GREEN}✓ 依赖安装完成${NC}"
else
    echo -e "${GREEN}✓ 所有依赖已安装${NC}"
fi

# 检查端口占用并清理
echo -e "${YELLOW}[5/5] 检查端口...${NC}"

# 检查后端端口
if lsof -Pi :$BACKEND_PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${YELLOW}端口 $BACKEND_PORT 被占用，正在清理...${NC}"
    lsof -Pi :$BACKEND_PORT -sTCP:LISTEN -t | xargs kill -9 2>/dev/null || true
    sleep 1
fi

# 检查前端端口
if lsof -Pi :$FRONTEND_PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${YELLOW}端口 $FRONTEND_PORT 被占用，正在清理...${NC}"
    lsof -Pi :$FRONTEND_PORT -sTCP:LISTEN -t | xargs kill -9 2>/dev/null || true
    sleep 1
fi

echo -e "${GREEN}✓ 端口检查完成${NC}"
echo ""

# 启动后端服务
echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  启动服务${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

echo -e "${YELLOW}[1/2] 启动后端服务 (端口: $BACKEND_PORT)...${NC}"
cd "$SKILL_DIR"
python3 agent_service.py > /tmp/judicial_backend.log 2>&1 &
BACKEND_PID=$!
echo -e "${GREEN}✓ 后端服务已启动 (PID: $BACKEND_PID)${NC}"

# 等待后端服务启动
echo -e "${YELLOW}等待后端服务就绪...${NC}"
for i in {1..30}; do
    if curl -s http://localhost:$BACKEND_PORT/health > /dev/null 2>&1; then
        echo -e "${GREEN}✓ 后端服务已就绪${NC}"
        break
    fi
    sleep 1
    if [ $i -eq 30 ]; then
        echo -e "${RED}错误: 后端服务启动超时${NC}"
        echo -e "${YELLOW}查看日志: tail -f /tmp/judicial_backend.log${NC}"
        exit 1
    fi
done

# 启动前端 HTTP 服务器
echo -e "${YELLOW}[2/2] 启动前端服务 (端口: $FRONTEND_PORT)...${NC}"
cd "$SKILL_DIR"
python3 -m http.server $FRONTEND_PORT > /tmp/judicial_frontend.log 2>&1 &
FRONTEND_PID=$!
echo -e "${GREEN}✓ 前端服务已启动 (PID: $FRONTEND_PID)${NC}"

# 等待前端服务启动
sleep 2

echo ""
echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  服务启动完成！${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""
echo -e "${GREEN}后端 API:${NC} http://127.0.0.1:$BACKEND_PORT"
echo -e "${GREEN}测试页面:${NC} http://127.0.0.1:$FRONTEND_PORT/test.html"
echo -e "${GREEN}纯本地测试页:${NC} http://127.0.0.1:$FRONTEND_PORT/simple_test.html"
echo -e "${GREEN}健康检查:${NC} http://127.0.0.1:$BACKEND_PORT/health"
echo ""
echo -e "${YELLOW}日志文件:${NC}"
echo -e "  后端: /tmp/judicial_backend.log"
echo -e "  前端: /tmp/judicial_frontend.log"
echo ""
echo -e "${YELLOW}按 Ctrl+C 停止所有服务${NC}"
echo ""

# 打开浏览器（macOS）
if command -v open &> /dev/null; then
    echo -e "${YELLOW}正在打开浏览器...${NC}"
    sleep 1
    open "http://127.0.0.1:$FRONTEND_PORT/test.html"
fi

# 等待用户中断
trap 'echo ""; echo -e "${YELLOW}正在停止服务...${NC}"; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true; echo -e "${GREEN}服务已停止${NC}"; exit 0' INT

# 保持脚本运行
wait
