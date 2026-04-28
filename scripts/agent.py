#!/usr/bin/env python3
"""
司法冻结预警核查 Skill - OpenClaw 原生版本

此脚本由 OpenClaw 直接加载执行，无需启动独立 HTTP 服务。

使用方式：
    通过 OpenClaw API 调用：
    POST /api/v1/skills/invoke
    {
        "skill": "judicial-freeze-risk-skill",
        "action": "start",
        "session_id": "xxx",
        "context": {...},
        "form_data": {...}
    }
"""

import os
import json
import uuid
from typing import Dict, Any, List, Optional

# 尝试导入 OpenAI，如果不可用则使用默认逻辑
try:
    from openai import OpenAI
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    client = None

# 会话存储（简单内存存储，生产环境应使用 Redis）
session_store: Dict[str, Dict] = {}


def main():
    """
    OpenClaw 调用入口
    
    OpenClaw 会将请求体作为 stdin 传入，或作为参数传入。
    这里我们假设通过环境变量或参数接收请求。
    """
    import sys
    
    # 从 stdin 读取请求（OpenClaw 标准方式）
    if not sys.stdin.isatty():
        request_data = sys.stdin.read()
        if request_data:
            request = json.loads(request_data)
            response = handle(request)
            print(json.dumps(response, ensure_ascii=False))
            return
    
    # 从命令行参数读取（备选）
    if len(sys.argv) > 1:
        request = json.loads(sys.argv[1])
        response = handle(request)
        print(json.dumps(response, ensure_ascii=False))
        return
    
    # 测试模式
    print("司法冻结预警核查 Skill - OpenClaw 原生版本")
    print("用法: echo '{...}' | python agent.py")


def handle(request: Dict[str, Any]) -> Dict[str, Any]:
    """处理请求"""
    action = request.get("action")
    
    handlers = {
        "start": handle_start,
        "add_custom_direction": handle_add_custom_direction,
        "select_directions": handle_select_directions,
        "request_next_directions": handle_request_next_directions,
        "finalize": handle_finalize,
        "get_current_step": handle_get_current_step,
    }
    
    handler = handlers.get(action)
    if handler:
        return handler(request)
    else:
        return {
            "error": f"Unknown action: {action}",
            "session_id": request.get("session_id", ""),
            "step": 0,
            "type": "error",
            "message": f"不支持的操作: {action}",
            "actions": [],
            "payload": {}
        }


def handle_start(request: Dict[str, Any]) -> Dict[str, Any]:
    """启动新会话"""
    session_id = request.get("session_id") or str(uuid.uuid4())
    form_data = request.get("form_data", {})
    
    base_facts = {
        "customer_name": "XX制造有限公司",
        "freeze_amount": 5000000,
        "credit_balance": 15000000,
        "freeze_ratio": 0.3333,
        "customer_type": "general"
    }
    
    directions = plan_initial_directions()
    
    context = {
        "session_id": session_id,
        "customer_id": form_data.get("customer_id"),
        "alert_id": form_data.get("alert_id"),
        "stage": "waiting_direction_selection",
        "base_facts": base_facts,
        "directions": directions,
        "selected_direction_ids": [],
        "findings": [],
        "analysis": {}
    }
    
    session_store[session_id] = context
    
    return {
        "session_id": session_id,
        "step": 1,
        "type": "direction_planning",
        "message": "请选择需要核查的方向",
        "actions": ["select_directions", "add_custom_direction"],
        "payload": {
            "base_facts": base_facts,
            "directions": directions
        },
        "context_update": context
    }


def handle_select_directions(request: Dict[str, Any]) -> Dict[str, Any]:
    """选择并执行核查方向"""
    session_id = request.get("session_id")
    form_data = request.get("form_data", {})
    
    context = session_store.get(session_id)
    if not context:
        return error_response(session_id, "会话不存在")
    
    selected_ids = form_data.get("selected_direction_ids", [])
    context["selected_direction_ids"] = selected_ids
    
    findings = []
    for direction in context["directions"]:
        if direction["directionId"] not in selected_ids:
            continue
        
        task_results = execute_direction(direction["directionId"])
        finding = build_finding(direction, task_results)
        findings.append(finding)
        
        context["base_facts"].update(task_results)
        direction["status"] = "executed"
    
    context["findings"] = findings
    
    return {
        "session_id": session_id,
        "step": 2,
        "type": "finding_summary",
        "message": "核查完成，请查看结果",
        "actions": ["request_next_directions", "finalize"],
        "payload": {"findings": findings},
        "context_update": context
    }


def handle_finalize(request: Dict[str, Any]) -> Dict[str, Any]:
    """完成评估 - 调用 LLM 进行风险评估"""
    session_id = request.get("session_id")
    
    context = session_store.get(session_id)
    if not context:
        return error_response(session_id, "会话不存在")
    
    # 使用 LLM 或默认逻辑
    if LLM_AVAILABLE and os.getenv("OPENAI_API_KEY"):
        result = llm_risk_assessment(context)
    else:
        result = default_risk_assessment(context)
    
    return {
        "session_id": session_id,
        "step": 4,
        "type": "risk_check_result",
        "message": "核查完成",
        "actions": ["end"],
        "payload": {
            "risk_level": result["risk_level"],
            "summary": result["summary"],
            "facts": result["facts"],
            "judgement": result["judgement"],
            "actions": result["actions"],
            "llm_enabled": LLM_AVAILABLE
        },
        "context_update": context
    }


def llm_risk_assessment(context: Dict) -> Dict:
    """使用 LLM 进行风险评估"""
    base_facts = context.get("base_facts", {})
    findings = context.get("findings", [])
    
    findings_text = "\n".join([
        f"- {f['title']}: {f['summary']} (风险信号: {f['riskSignal']})"
        for f in findings
    ])
    
    prompt = f"""请基于以下司法冻结预警信息，进行专业的风险评估：

【基础事实】
- 客户名称: {base_facts.get('customer_name', 'N/A')}
- 冻结金额: {base_facts.get('freeze_amount', 0):,} 元
- 授信余额: {base_facts.get('credit_balance', 0):,} 元
- 冻结比例: {base_facts.get('freeze_ratio', 0):.2%}

【核查发现】
{findings_text}

请输出以下格式的评估结果：
1. 风险等级 (high/medium/low)
2. 综合评分 (0-100)
3. 风险摘要 (50字以内)
4. 判断依据 (详细说明)
5. 建议处置措施 (3-5条)
"""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": "你是一个专业的银行风险评估专家，擅长分析司法冻结风险。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=1000
        )
        
        content = response.choices[0].message.content
        return parse_llm_response(content)
        
    except Exception as e:
        print(f"LLM 调用失败: {e}", file=os.sys.stderr)
        return default_risk_assessment(context)


def parse_llm_response(content: str) -> Dict:
    """解析 LLM 响应"""
    content_lower = content.lower()
    
    if "high" in content_lower or "高" in content:
        risk_level = "high"
    elif "low" in content_lower or "低" in content:
        risk_level = "low"
    else:
        risk_level = "medium"
    
    suggested_actions = {
        "high": ["暂停新增授信", "加强账户监控", "要求补充担保", "启动预警机制"],
        "medium": ["加强账户监控", "持续跟踪司法进展", "定期复核"],
        "low": ["纳入常规监控", "保持关注"]
    }
    
    return {
        "risk_level": risk_level,
        "summary": f"综合判断风险等级为 {risk_level}",
        "facts": [{"label": "LLM 分析", "value": "已完成"}],
        "judgement": {
            "conclusion": f"该客户当前风险等级判定为 {risk_level}",
            "basis": content[:200]
        },
        "actions": suggested_actions.get(risk_level, ["纳入常规监控"])
    }


def default_risk_assessment(context: Dict) -> Dict:
    """默认风险评估逻辑"""
    base_facts = context.get("base_facts", {})
    
    score = 75
    matched_rules = []
    
    if base_facts.get("is_core_account"):
        score -= 20
        matched_rules.append("核心账户被冻结，-20分")
    
    if base_facts.get("is_execution"):
        score -= 15
        matched_rules.append("涉及执行案件，-15分")
    
    risk_level = "low" if score >= 80 else "medium" if score >= 60 else "high"
    
    suggested_actions = {
        "high": ["暂停新增授信", "加强账户监控", "要求补充担保"],
        "medium": ["加强账户监控", "持续跟踪司法进展"],
        "low": ["纳入常规监控"]
    }
    
    return {
        "risk_level": risk_level,
        "summary": f"综合判断风险等级为 {risk_level}",
        "facts": [{"label": "规则得分", "value": score}],
        "judgement": {
            "conclusion": f"该客户当前风险等级判定为 {risk_level}",
            "basis": "；".join(matched_rules)
        },
        "actions": suggested_actions[risk_level]
    }


def handle_add_custom_direction(request: Dict[str, Any]) -> Dict[str, Any]:
    """添加自定义核查方向"""
    session_id = request.get("session_id")
    form_data = request.get("form_data", {})
    
    context = session_store.get(session_id)
    if not context:
        return error_response(session_id, "会话不存在")
    
    custom_text = form_data.get("custom_direction", "").strip()
    if custom_text:
        new_direction = {
            "directionId": f"custom_{str(uuid.uuid4())[:8]}",
            "title": custom_text,
            "description": "用户自定义核查方向",
            "priority": "medium",
            "recommended": False,
            "status": "suggested"
        }
        context["directions"].append(new_direction)
    
    return {
        "session_id": session_id,
        "step": 1,
        "type": "direction_planning",
        "message": "已添加自定义方向",
        "actions": ["select_directions", "add_custom_direction"],
        "payload": {
            "base_facts": context["base_facts"],
            "directions": context["directions"]
        },
        "context_update": context
    }


def handle_request_next_directions(request: Dict[str, Any]) -> Dict[str, Any]:
    """请求下一步核查方向"""
    session_id = request.get("session_id")
    
    context = session_store.get(session_id)
    if not context:
        return error_response(session_id, "会话不存在")
    
    next_directions = [
        {
            "directionId": "guarantee_status",
            "title": "担保情况核查",
            "description": "核查客户对外担保情况",
            "priority": "medium",
            "recommended": False,
            "status": "suggested"
        },
        {
            "directionId": "industry_risk",
            "title": "行业风险分析",
            "description": "分析客户所属行业风险状况",
            "priority": "low",
            "recommended": False,
            "status": "suggested"
        }
    ]
    
    context["directions"] = next_directions
    context["selected_direction_ids"] = []
    
    return {
        "session_id": session_id,
        "step": 3,
        "type": "direction_planning",
        "message": "请选择下一步核查方向",
        "actions": ["select_directions", "finalize"],
        "payload": {
            "base_facts": context["base_facts"],
            "directions": next_directions,
            "existing_findings": context["findings"]
        },
        "context_update": context
    }


def handle_get_current_step(request: Dict[str, Any]) -> Dict[str, Any]:
    """获取当前步骤"""
    session_id = request.get("session_id")
    
    context = session_store.get(session_id)
    if not context:
        return error_response(session_id, "会话不存在")
    
    return {
        "session_id": session_id,
        "step": 1,
        "type": "direction_planning",
        "message": "会话已恢复",
        "actions": ["select_directions", "add_custom_direction"],
        "payload": {
            "base_facts": context["base_facts"],
            "directions": context["directions"]
        },
        "context_update": None
    }


def error_response(session_id: str, message: str) -> Dict[str, Any]:
    """错误响应"""
    return {
        "session_id": session_id or "",
        "step": 0,
        "type": "error",
        "message": message,
        "actions": [],
        "payload": {"error": message}
    }


def plan_initial_directions() -> List[Dict]:
    """规划初始核查方向"""
    return [
        {
            "directionId": "account_relationship",
            "title": "账户关联关系核查",
            "description": "核查冻结账户与客户的关联关系",
            "priority": "high",
            "recommended": True,
            "status": "suggested"
        },
        {
            "directionId": "freeze_reason",
            "title": "冻结原因深度分析",
            "description": "分析司法冻结的具体原因和背景",
            "priority": "high",
            "recommended": True,
            "status": "suggested"
        },
        {
            "directionId": "historical_litigation",
            "title": "历史诉讼记录核查",
            "description": "核查客户历史诉讼和执行记录",
            "priority": "medium",
            "recommended": False,
            "status": "suggested"
        },
        {
            "directionId": "cash_flow_analysis",
            "title": "现金流异常分析",
            "description": "分析近期现金流是否有异常情况",
            "priority": "medium",
            "recommended": False,
            "status": "suggested"
        }
    ]


def execute_direction(direction_id: str) -> Dict:
    """执行核查方向"""
    if direction_id == "account_relationship":
        return {
            "is_core_account": True,
            "account_holder": "XX制造有限公司",
            "relationship": "主体账户"
        }
    elif direction_id == "freeze_reason":
        return {
            "freeze_court": "某某市中级人民法院",
            "case_type": "经济纠纷",
            "is_execution": True
        }
    elif direction_id == "historical_litigation":
        return {
            "historical_case_count": 3,
            "last_case_year": 2023
        }
    elif direction_id == "cash_flow_analysis":
        return {
            "large_return_anomaly": False,
            "recent_transaction_volume": "normal"
        }
    elif direction_id.startswith("custom_"):
        return {"custom_direction_result": "自定义方向核查完成"}
    return {}


def build_finding(direction: Dict, task_results: Dict) -> Dict:
    """构建核查发现"""
    direction_id = direction["directionId"]
    
    if direction_id == "account_relationship":
        risk_signal = "high" if task_results.get("is_core_account") else "medium"
        summary = f"冻结账户为客户核心账户，账户名：{task_results['account_holder']}，关系：{task_results['relationship']}"
    elif direction_id == "freeze_reason":
        risk_signal = "high" if task_results.get("is_execution") else "medium"
        summary = f"冻结法院：{task_results['freeze_court']}，案件类型：{task_results['case_type']}，涉及执行：是"
    elif direction_id == "historical_litigation":
        risk_signal = "medium"
        summary = f"历史诉讼记录 {task_results['historical_case_count']} 条，最近一次：{task_results['last_case_year']} 年"
    elif direction_id == "cash_flow_analysis":
        risk_signal = "low" if not task_results.get("large_return_anomaly") else "medium"
        summary = f"现金流状态：{task_results['recent_transaction_volume']}"
    else:
        risk_signal = "medium"
        summary = "核查完成"
    
    return {
        "findingId": str(uuid.uuid4()),
        "directionId": direction_id,
        "title": direction["title"],
        "summary": summary,
        "riskSignal": risk_signal
    }


if __name__ == "__main__":
    main()
