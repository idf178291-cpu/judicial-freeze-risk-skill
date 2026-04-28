#!/usr/bin/env python3
"""
司法冻结预警核查 Skill - 知识目录驱动版

核心特性：
1. 从 knowledge/ 目录动态加载业务知识
2. 根据 trigger_conditions 动态筛选核查方向
3. 基于 risk_rules.json 进行规则驱动的风险评估
4. 支持 LLM 增强分析（调用 OpenClaw 主模型）
"""

import json
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional


class KnowledgeLoader:
    """知识加载器 - 从 knowledge/ 目录加载业务知识"""
    
    def __init__(self, knowledge_dir: str = "knowledge"):
        self.knowledge_dir = Path(knowledge_dir)
    
    def _load_json(self, filename: str) -> Dict[str, Any]:
        file_path = self.knowledge_dir / filename
        if not file_path.exists():
            return {}
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    
    def load_metadata(self) -> Dict[str, Any]:
        return self._load_json("metadata.json")
    
    def load_directions(self) -> List[Dict[str, Any]]:
        return self._load_json("directions.json").get("directions", [])
    
    def load_risk_rules(self) -> Dict[str, Any]:
        return self._load_json("risk_rules.json")
    
    def load_tool_mapping(self) -> Dict[str, List[Dict[str, Any]]]:
        return self._load_json("tool_mapping.json").get("tool_mapping", {})
    
    def load_analysis_templates(self) -> Dict[str, Any]:
        return self._load_json("analysis_templates.json")
    
    def get_tools_for_direction(self, direction_id: str) -> List[Dict[str, Any]]:
        return self.load_tool_mapping().get(direction_id, [])


class DirectionPlanner:
    """方向规划器 - 根据基础事实动态规划核查方向（支持 LLM 生成）"""
    
    def __init__(self, knowledge_loader: KnowledgeLoader, use_llm: bool = True):
        self.knowledge_loader = knowledge_loader
        self.use_llm = use_llm
        # 延迟导入 LLM 规划器
        self._llm_planner = None
    
    def _get_llm_planner(self):
        """延迟初始化 LLM 规划器"""
        if self._llm_planner is None:
            from llm_direction_planner import LLMDirectionPlanner
            self._llm_planner = LLMDirectionPlanner()
        return self._llm_planner
    
    def plan_directions(self, base_facts: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        根据基础事实动态规划核查方向
        
        策略：
        1. 首先使用 LLM 生成个性化方向（如果启用）
        2. 然后使用规则筛选基础方向
        3. 合并去重并按优先级排序
        """
        # 加载基础方向定义
        base_directions = self.knowledge_loader.load_directions()
        
        # 使用规则筛选基础方向
        rule_filtered = []
        for d in base_directions:
            conditions = d.get("trigger_conditions", [])
            if self._eval_conditions(conditions, base_facts):
                rule_filtered.append(d)
        
        # 如果使用 LLM，生成个性化方向
        if self.use_llm:
            try:
                llm_planner = self._get_llm_planner()
                llm_directions = llm_planner.plan_directions_with_llm(base_facts, base_directions)
                # 合并 LLM 方向和规则方向
                return llm_planner.merge_directions(llm_directions, rule_filtered)
            except Exception as e:
                print(f"LLM 方向生成失败，使用规则方向: {e}")
                return self._sort_by_priority(rule_filtered)
        
        # 不使用 LLM，直接返回规则筛选的方向
        return self._sort_by_priority(rule_filtered)
    
    def _eval_conditions(self, conditions: List[str], context: Dict[str, Any]) -> bool:
        """评估触发条件"""
        if not conditions:
            return True
        
        safe_context = dict(context)
        safe_context.update({"true": True, "false": False})
        
        for expr in conditions:
            try:
                if not eval(expr, {"__builtins__": {}}, safe_context):
                    return False
            except Exception:
                return False
        return True
    
    def _sort_by_priority(self, directions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """按优先级排序"""
        priority_score = {"high": 3, "medium": 2, "low": 1}
        return sorted(
            directions,
            key=lambda x: (
                x.get("recommended", False),
                priority_score.get(x.get("priority", "low"), 1)
            ),
            reverse=True
        )


class RiskRuleEngine:
    """风险规则引擎 - 基于规则进行风险评估"""
    
    def __init__(self, knowledge_loader: KnowledgeLoader):
        self.knowledge_loader = knowledge_loader
    
    def assess_risk(self, base_facts: Dict[str, Any], findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        基于规则进行风险评估
        
        1. 加载风险规则
        2. 评估每条规则
        3. 计算综合得分
        4. 确定风险等级
        """
        rules_config = self.knowledge_loader.load_risk_rules()
        base_score = rules_config.get("base_score", 75)
        rules = rules_config.get("rules", [])
        thresholds = rules_config.get("thresholds", {})
        suggestions_config = rules_config.get("suggestions", {})
        
        score = base_score
        matched_rules = []
        
        # 构建评估上下文
        eval_context = self._build_eval_context(base_facts, findings)
        
        for rule in rules:
            if self._eval_rule(rule, eval_context):
                score += rule.get("score_delta", 0)
                matched_rules.append(rule)
        
        # 确定风险等级
        risk_level = self._determine_level(score, thresholds)
        
        # 获取建议措施
        suggestions = suggestions_config.get(risk_level, [])
        
        return {
            "score": score,
            "risk_level": risk_level,
            "matched_rules": matched_rules,
            "suggestions": suggestions
        }
    
    def _build_eval_context(self, base_facts: Dict[str, Any], findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        """构建规则评估上下文"""
        context = dict(base_facts)
        
        # 从 findings 中提取关键信息
        for finding in findings:
            direction_id = finding.get("direction_id", "")
            if direction_id == "core_account_check":
                context["is_core_account"] = finding.get("result", {}).get("is_core_account", False)
            elif direction_id == "execution_stage_check":
                context["is_execution"] = finding.get("result", {}).get("is_execution", False)
            elif direction_id == "freeze_history_check":
                context["freeze_count_6m"] = finding.get("result", {}).get("freeze_count_6m", 0)
            elif direction_id == "cashflow_anomaly_check":
                context["large_return_anomaly"] = finding.get("result", {}).get("large_return_anomaly", False)
            elif direction_id == "repayment_source_check":
                context["repayment_affected"] = finding.get("result", {}).get("repayment_affected", False)
            elif direction_id == "guarantee_check":
                context["total_guarantee_amount"] = finding.get("result", {}).get("total_guarantee_amount", 0)
            elif direction_id == "industry_risk_check":
                context["industry_risk_level"] = finding.get("result", {}).get("industry_risk_level", "low")
        
        return context
    
    def _eval_rule(self, rule: Dict[str, Any], context: Dict[str, Any]) -> bool:
        """评估单条规则"""
        condition = rule.get("condition", "")
        if not condition:
            return False
        
        safe_context = dict(context)
        safe_context.update({"true": True, "false": False})
        
        try:
            return bool(eval(condition, {"__builtins__": {}}, safe_context))
        except Exception:
            return False
    
    def _determine_level(self, score: int, thresholds: Dict[str, int]) -> str:
        """确定风险等级"""
        if score < thresholds.get("high", 60):
            return "high"
        elif score < thresholds.get("medium", 80):
            return "medium"
        else:
            return "low"


class SkillExecutor:
    """Skill 执行器"""
    
    def __init__(self, knowledge_dir: str = None, use_llm: bool = True):
        # 自动检测 knowledge 目录路径
        if knowledge_dir is None:
            script_dir = Path(__file__).resolve().parent
            knowledge_dir = script_dir.parent / "knowledge"
        
        self.knowledge_loader = KnowledgeLoader(str(knowledge_dir))
        self.direction_planner = DirectionPlanner(self.knowledge_loader, use_llm=use_llm)
        self.risk_engine = RiskRuleEngine(self.knowledge_loader)
        self.session_store: Dict[str, Dict] = {}
        self.use_llm = use_llm
    
    def handle(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理请求"""
        action = request.get("action")
        
        handlers = {
            "start": self.handle_start,
            "select_directions": self.handle_select_directions,
            "finalize": self.handle_finalize,
            "request_next_directions": self.handle_request_next_directions,
        }
        
        handler = handlers.get(action)
        if handler:
            return handler(request)
        else:
            return self.error_response(request.get("session_id"), f"不支持的操作: {action}")
    
    def handle_start(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """启动新会话"""
        session_id = request.get("session_id") or str(uuid.uuid4())
        form_data = request.get("form_data", {})
        
        # 初始化基础事实
        base_facts = {
            "customer_name": form_data.get("customer_name", "XX制造有限公司"),
            "freeze_amount": form_data.get("freeze_amount", 5000000),
            "credit_balance": form_data.get("credit_balance", 15000000),
            "freeze_ratio": form_data.get("freeze_ratio", 0.3333),
            "customer_type": form_data.get("customer_type", "一般客户"),
            "industry": form_data.get("industry", ""),
            "freeze_court": form_data.get("freeze_court", ""),
            "case_type": form_data.get("case_type", ""),
            "alert_level": form_data.get("alert_level", "medium"),
        }
        
        # 动态规划核查方向（支持 LLM 生成）
        directions = self.direction_planner.plan_directions(base_facts)
        
        # 区分 LLM 生成和规则生成的方向
        llm_directions = [d for d in directions if d.get("source") == "llm_generated"]
        rule_directions = [d for d in directions if d.get("source") != "llm_generated"]
        
        context = {
            "session_id": session_id,
            "customer_id": form_data.get("customer_id"),
            "alert_id": form_data.get("alert_id"),
            "base_facts": base_facts,
            "directions": directions,
            "selected_direction_ids": [],
            "findings": [],
            "use_llm": self.use_llm,
        }
        
        self.session_store[session_id] = context
        
        return {
            "session_id": session_id,
            "step": 1,
            "type": "direction_planning",
            "message": "请选择需要核查的方向",
            "actions": ["select_directions", "add_custom_direction"],
            "payload": {
                "base_facts": base_facts,
                "directions": directions,
                "llm_generated_count": len(llm_directions),
                "rule_based_count": len(rule_directions),
                "generation_method": "llm" if self.use_llm else "rule"
            },
            "context_update": context
        }
    
    def handle_select_directions(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """选择并执行核查方向"""
        session_id = request.get("session_id")
        form_data = request.get("form_data", {})
        
        context = self.session_store.get(session_id)
        if not context:
            return self.error_response(session_id, "会话不存在")
        
        selected_ids = form_data.get("selected_direction_ids", [])
        context["selected_direction_ids"] = selected_ids
        
        # 执行每个方向的核查（模拟）
        findings = []
        for direction_id in selected_ids:
            finding = self._execute_direction(direction_id, context)
            if finding:
                findings.append(finding)
        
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
    
    def handle_finalize(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """完成评估"""
        session_id = request.get("session_id")
        
        context = self.session_store.get(session_id)
        if not context:
            return self.error_response(session_id, "会话不存在")
        
        base_facts = context.get("base_facts", {})
        findings = context.get("findings", [])
        
        # 基于规则进行风险评估
        assessment = self.risk_engine.assess_risk(base_facts, findings)
        
        return {
            "session_id": session_id,
            "step": 3,
            "type": "risk_check_result",
            "message": "核查完成",
            "actions": ["request_next_directions", "end"],
            "payload": {
                "risk_level": assessment["risk_level"],
                "score": assessment["score"],
                "summary": f"综合判断风险等级为 {assessment['risk_level']}",
                "facts": [
                    {"label": "规则得分", "value": assessment["score"]},
                    {"label": "触发规则数", "value": len(assessment["matched_rules"])}
                ],
                "judgement": {
                    "conclusion": f"该客户当前风险等级判定为 {assessment['risk_level']}",
                    "basis": "；".join([r["name"] for r in assessment["matched_rules"]])
                },
                "actions": assessment["suggestions"],
                "matched_rules": assessment["matched_rules"]
            },
            "context_update": context
        }
    
    def handle_request_next_directions(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        基于当前发现，使用 LLM 推荐下一步核查方向
        """
        session_id = request.get("session_id")
        
        context = self.session_store.get(session_id)
        if not context:
            return self.error_response(session_id, "会话不存在")
        
        base_facts = context.get("base_facts", {})
        findings = context.get("findings", [])
        
        # 构建增强的上下文，包含已执行的发现
        enhanced_context = dict(base_facts)
        enhanced_context["findings_summary"] = [
            {
                "title": f.get("title", ""),
                "risk_signal": f.get("risk_signal", "low"),
                "summary": f.get("summary", "")
            }
            for f in findings
        ]
        
        # 使用 LLM 生成下一步方向
        if self.use_llm:
            try:
                from llm_direction_planner import LLMDirectionPlanner
                llm_planner = LLMDirectionPlanner()
                
                # 构建 Prompt 让 LLM 基于当前发现推荐下一步
                prompt = self._build_next_directions_prompt(enhanced_context, findings)
                llm_response = llm_planner._call_model(prompt)
                
                if llm_response:
                    next_directions = llm_planner._parse_llm_directions(llm_response)
                    # 标记为 LLM 推荐的下一步
                    for d in next_directions:
                        d["source"] = "llm_recommended"
                        d["rationale"] = "基于当前发现，LLM 推荐的下一步核查方向"
                    
                    return {
                        "session_id": session_id,
                        "step": 2,
                        "type": "next_directions",
                        "message": "基于当前发现，推荐以下核查方向",
                        "actions": ["select_directions", "add_custom_direction"],
                        "payload": {
                            "directions": next_directions,
                            "llm_recommended_count": len(next_directions),
                            "based_on_findings": len(findings)
                        },
                        "context_update": context
                    }
            except Exception as e:
                print(f"LLM 推荐方向失败: {e}")
        
        # LLM 失败或禁用，返回空列表
        return {
            "session_id": session_id,
            "step": 2,
            "type": "next_directions",
            "message": "暂无推荐方向",
            "actions": ["add_custom_direction"],
            "payload": {
                "directions": [],
                "llm_recommended_count": 0,
                "based_on_findings": len(findings)
            },
            "context_update": context
        }
    
    def _build_next_directions_prompt(self, context: Dict[str, Any], findings: List[Dict[str, Any]]) -> str:
        """构建推荐下一步方向的 Prompt"""
        
        prompt = f"""你是一位资深的银行风险经理，正在处理一起司法冻结预警案件。

【案件基础事实】
- 客户名称: {context.get('customer_name', '未知')}
- 冻结金额: {context.get('freeze_amount', 0):,} 元
- 授信余额: {context.get('credit_balance', 0):,} 元
- 冻结占比: {context.get('freeze_ratio', 0):.2%}
- 客户类型: {context.get('customer_type', '一般客户')}
- 所属行业: {context.get('industry', '未知')}

【已完成的核查发现】
"""
        
        for i, f in enumerate(findings, 1):
            prompt += f"\n{i}. {f.get('title', '未命名')}\n"
            prompt += f"   风险信号: {f.get('risk_signal', 'low')}\n"
            prompt += f"   发现: {f.get('summary', '无')}\n"
        
        prompt += """
【任务要求】
基于上述已完成的核查发现，分析还需要深入核查哪些方向。

请生成 2-4 个针对性的下一步核查方向，这些方向应该：
1. 基于已有发现深入挖掘
2. 针对高风险信号进行验证
3. 补充尚未覆盖的风险维度

每个方向必须包含以下字段：
- id: 方向唯一标识
- title: 方向标题
- category: 分类
- priority: 优先级（high/medium/low）
- description: 详细描述
- recommended: 是否推荐（true）
- trigger_conditions: 触发条件
- rationale: 为什么这是下一步重点

【输出格式】
请直接返回 JSON 数组：
[
  {"id": "xxx", "title": "xxx", "category": "xxx", "priority": "high", "description": "xxx", "recommended": true, "trigger_conditions": [], "rationale": "xxx"}
]
"""
        return prompt
    
    def _execute_direction(self, direction_id: str, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """执行单个方向的核查（模拟）"""
        # 获取工具映射
        tools = self.knowledge_loader.get_tools_for_direction(direction_id)
        
        # 模拟执行结果
        if direction_id == "core_account_check":
            return {
                "direction_id": direction_id,
                "title": "账户关联关系核查",
                "summary": "冻结账户为客户核心账户，账户名：XX制造有限公司，关系：主体账户",
                "risk_signal": "high",
                "result": {"is_core_account": True}
            }
        elif direction_id == "execution_stage_check":
            return {
                "direction_id": direction_id,
                "title": "冻结原因深度分析",
                "summary": "冻结法院：某某市中级人民法院，案件类型：经济纠纷，涉及执行：是",
                "risk_signal": "high",
                "result": {"is_execution": True}
            }
        elif direction_id == "freeze_history_check":
            return {
                "direction_id": direction_id,
                "title": "历史诉讼记录核查",
                "summary": "历史冻结记录 2 条，最近一次：2024年3月",
                "risk_signal": "medium",
                "result": {"freeze_count_6m": 2}
            }
        elif direction_id == "cashflow_anomaly_check":
            return {
                "direction_id": direction_id,
                "title": "现金流异常分析",
                "summary": "近3个月大额回款存在异常，需进一步核查",
                "risk_signal": "medium",
                "result": {"large_return_anomaly": True}
            }
        else:
            return {
                "direction_id": direction_id,
                "title": "核查完成",
                "summary": "该方向核查已完成，未发现明显异常",
                "risk_signal": "low",
                "result": {}
            }
    
    def error_response(self, session_id: str, message: str) -> Dict[str, Any]:
        """错误响应"""
        return {
            "session_id": session_id or "",
            "step": 0,
            "type": "error",
            "message": message,
            "actions": [],
            "payload": {"error": message}
        }


def main():
    """命令行入口"""
    import sys
    import argparse
    
    # 解析参数
    parser = argparse.ArgumentParser(description="司法冻结预警核查 Skill")
    parser.add_argument("--no-llm", action="store_true", help="不使用 LLM 生成方向")
    args = parser.parse_args()
    
    use_llm = not args.no_llm
    executor = SkillExecutor(use_llm=use_llm)
    
    if not sys.stdin.isatty():
        request_data = sys.stdin.read()
        if request_data:
            request = json.loads(request_data)
            response = executor.handle(request)
            print(json.dumps(response, ensure_ascii=False))
            return
    
    print("司法冻结预警核查 Skill - 知识目录驱动版")
    print("用法: echo '{...}' | python skill_runner.py")
    print("选项: --no-llm 禁用 LLM 方向生成")


if __name__ == "__main__":
    main()
