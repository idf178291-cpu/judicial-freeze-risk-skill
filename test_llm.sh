#!/bin/bash
# 测试 LLM 方向生成

cd /Users/idf/.openclaw/workspace/skills/judicial-freeze-risk-skill

# 激活虚拟环境
source venv/bin/activate

echo "=== 测试 1: 规则模式（禁用 LLM） ==="
echo '{"action": "start", "form_data": {"customer_name": "测试公司", "freeze_amount": 5000000, "credit_balance": 15000000}}' | python scripts/skill_runner.py --no-llm | python -m json.tool

echo ""
echo "=== 测试 2: LLM 模式（需要配置 API KEY） ==="
echo '{"action": "start", "form_data": {"customer_name": "XX制造有限公司", "freeze_amount": 8000000, "credit_balance": 20000000, "freeze_ratio": 0.4, "industry": "机械制造", "case_type": "合同纠纷"}}' | python scripts/skill_runner.py | python -m json.tool
