#!/usr/bin/env python3
"""
LLM 驱动的核查方向规划器

基于 OpenClaw 配置调用主模型生成核查方向建议
参考信用中国技能 captcha_recognizer.py 的模型调用方式
"""

import json
import os
import requests
from pathlib import Path
from typing import Dict, Any, List, Optional


def get_openclaw_primary_model():
    """获取 OpenClaw 主模型配置"""
    config_path = Path.home() / ".openclaw" / "openclaw.json"
    if not config_path.exists():
        print("⚠️ OpenClaw 配置文件不存在")
        return None

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    # 获取主模型配置
    primary_model = (
        config.get("agents", {})
        .get("defaults", {})
        .get("model", {})
        .get("primary", "")
    )
    
    if not primary_model or "/" not in primary_model:
        print("⚠️ 未配置主模型")
        return None
    
    provider_key, model_id = primary_model.split("/", 1)
    
    providers = config.get("models", {}).get("providers", {})
    if provider_key not in providers:
        print(f"⚠️ 主模型 provider {provider_key} 不存在")
        return None
    
    provider_config = providers[provider_key]
    base_url = provider_config.get("baseUrl", "")
    api_key = provider_config.get("apiKey", "")
    
    if not base_url or not api_key:
        print(f"⚠️ 主模型 provider {provider_key} 配置不完整")
        return None
    
    print(f"✓ 使用主模型: {provider_key}/{model_id}")
    return {
        "baseUrl": base_url,
        "apiKey": api_key,
        "model": model_id,
        "provider": provider_key,
    }


class LLMDirectionPlanner:
    """LLM 驱动的方向规划器 - 动态生成核查方向"""
    
    def __init__(self):
        self._config = None
    
    def _get_config(self):
        """获取主模型配置"""
        if self._config is None:
            self._config = get_openclaw_primary_model()
        return self._config
    
    def _call_model(self, prompt: str) -> str:
        """调用 OpenClaw 主模型"""
        config = self._get_config()
        if not config:
            return ""
        
        base_url = config["baseUrl"]
        api_key = config["apiKey"]
        model = config["model"]
        provider = config["provider"]
        
        messages = [
            {"role": "system", "content": "你是一位专业���银行风险经理，擅长司法冻结风险分析。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            
            api_url = f"{base_url.rstrip('/')}/chat/completions"
            payload = {"model": model, "messages": messages, "max_tokens": 2000}
            
            print(f"  调用 {provider}/{model}...")
            response = requests.post(api_url, headers=headers, json=payload, timeout=120)
            
            print(f"  响应状态: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                return result["choices"][0]["message"]["content"]
            else:
                print(f"  错误: {response.text[:200]}")
                return ""
        except Exception as e:
            print(f"调用主模型失败: {e}")
            return ""
    
    def plan_directions_with_llm(
        self, 
        base_facts: Dict[str, Any],
        existing_directions: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        使用 LLM 动态生成核查方向建议
        
        Args:
            base_facts: 案件基础事实
            existing_directions: 已有的方向定义（可选，用于参考）
        
        Returns:
            动态生成的核查方向列表
        """
        # 构建 Prompt
        prompt = self._build_direction_planning_prompt(base_facts, existing_directions)
        
        # 调用 OpenClaw 主模型
        llm_response = self._call_model(prompt)
        
        if not llm_response:
            print("主模型调用失败，回退到规则方向")
            return []
        
        # 解析 LLM 返回的 JSON
        try:
            directions = self._parse_llm_directions(llm_response)
            return directions
        except Exception as e:
            print(f"LLM 解析失败，回退到规则方向: {e}")
            return []
    
    def _build_direction_planning_prompt(
        self, 
        base_facts: Dict[str, Any],
        existing_directions: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """构建方向规划的 Prompt"""
        
        prompt = f"""你是一位资深的银行风险经理，正在处理一起司法冻结预警案件。

【案件基础事实】
- 客户名称: {base_facts.get('customer_name', '未知')}
- 冻结金额: {base_facts.get('freeze_amount', 0):,} 元
- 授信余额: {base_facts.get('credit_balance', 0):,} 元
- 冻结占比: {base_facts.get('freeze_ratio', 0):.2%}
- 客户类型: {base_facts.get('customer_type', '一般客户')}
"""
        
        # 添加可选的额外信息
        if 'industry' in base_facts:
            prompt += f"- 所属行业: {base_facts['industry']}\n"
        if 'freeze_court' in base_facts:
            prompt += f"- 冻结法院: {base_facts['freeze_court']}\n"
        if 'case_type' in base_facts:
            prompt += f"- 案件类型: {base_facts['case_type']}\n"
        if 'alert_level' in base_facts:
            prompt += f"- 预警等级: {base_facts['alert_level']}\n"
        
        # 添加参考方向（如果有）
        if existing_directions:
            prompt += f"\n【参考核查方向模板】\n"
            for d in existing_directions[:5]:  # 只展示前5个作为参考
                prompt += f"- {d.get('title')}: {d.get('description', '')}\n"
        
        prompt += """
【任务要求】
请基于上述案件信息，分析风险特征，生成 3-5 个针对性的核查方向。

每个核查方向必须包含以下字段：
- id: 方向唯一标识（小写下划线格式）
- title: 方向标题（简洁明了）
- category: 分类（account_impact/history/litigation_stage/repayment/cashflow/guarantee/industry/custom）
- priority: 优先级（high/medium/low）
- description: 详细描述（说明为什么要核查这个方向）
- recommended: 是否推荐（true/false）
- trigger_conditions: 触发条件表达式列表
- rationale: 生成理由

【输出格式】
请直接返回 JSON 数组，不要包含 markdown 代码块标记：
[
  {"id": "xxx", "title": "xxx", "category": "xxx", "priority": "high", "description": "xxx", "recommended": true, "trigger_conditions": [], "rationale": "xxx"}
]

请确保生成的方向针对性强、覆盖全面、优先级合理。
"""
        return prompt
    

    
    def _parse_llm_directions(self, llm_response: str) -> List[Dict[str, Any]]:
        """解析 LLM 返回的方向列表"""
        # 清理可能的 markdown 代码块
        cleaned = llm_response.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()
        
        # 解析 JSON
        directions = json.loads(cleaned)
        
        # 验证并补充必要字段
        validated_directions = []
        for d in directions:
            validated = {
                "id": d.get("id", f"llm_direction_{len(validated_directions)}"),
                "title": d.get("title", "未命名方向"),
                "category": d.get("category", "custom"),
                "priority": d.get("priority", "medium"),
                "description": d.get("description", ""),
                "recommended": d.get("recommended", True),
                "trigger_conditions": d.get("trigger_conditions", []),
                "rationale": d.get("rationale", "由 LLM 动态生成"),
                "source": "llm_generated"  # 标记来源
            }
            validated_directions.append(validated)
        
        return validated_directions
    
    def _fallback_directions(self, base_facts: Dict[str, Any]) -> List[Dict[str, Any]]:
        """LLM 失败时的回退方向 - 由 DirectionPlanner 处理"""
        # 返回空列表，由 DirectionPlanner 使用规则方向
        return []
    
    def merge_directions(
        self, 
        llm_directions: List[Dict[str, Any]], 
        rule_directions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        合并 LLM 生成的方向和规则筛选的方向
        
        策略：
        1. 保留所有 LLM 生成的方向（标记为 llm_generated）
        2. 添加规则筛选出的方向中不在 LLM 结果中的
        3. 按优先级排序
        """
        # 去重：以 id 为准
        seen_ids = set()
        merged = []
        
        # 先添加 LLM 生成的方向
        for d in llm_directions:
            if d["id"] not in seen_ids:
                seen_ids.add(d["id"])
                merged.append(d)
        
        # 再添加规则方向中未包含的
        for d in rule_directions:
            if d["id"] not in seen_ids:
                seen_ids.add(d["id"])
                d["source"] = "rule_based"  # 标记来源
                merged.append(d)
        
        # 按优先级排序
        priority_score = {"high": 3, "medium": 2, "low": 1}
        merged.sort(
            key=lambda x: (
                x.get("recommended", False),
                priority_score.get(x.get("priority", "low"), 1)
            ),
            reverse=True
        )
        
        return merged


# 兼容旧接口的包装函数
def plan_directions_with_llm(
    base_facts: Dict[str, Any],
    existing_directions: Optional[List[Dict[str, Any]]] = None,
    use_llm: bool = True
) -> List[Dict[str, Any]]:
    """
    使用 LLM 生成核查方向的便捷函数
    
    Args:
        base_facts: 案件基础事实
        existing_directions: 已有的方向定义
        use_llm: 是否使用 LLM（False 则返回空列表，由规则方向处理）
    
    Returns:
        核查方向列表（LLM 生成）
    """
    if not use_llm:
        return []
    
    planner = LLMDirectionPlanner()
    return planner.plan_directions_with_llm(base_facts, existing_directions)


if __name__ == "__main__":
    # 测试
    test_facts = {
        "customer_name": "XX制造有限公司",
        "freeze_amount": 8000000,
        "credit_balance": 20000000,
        "freeze_ratio": 0.4,
        "customer_type": "制造业",
        "industry": "机械制造",
        "freeze_court": "某市中级人民法院",
        "case_type": "合同纠纷"
    }
    
    planner = LLMDirectionPlanner()
    
    print("=== 测试 OpenClaw 主模型调用 ===")
    
    # 获取配置
    config = planner._get_config()
    if config:
        print(f"✓ 配置成功: {config['provider']} / {config['model']}")
    else:
        print("✗ 配置失败")
        exit(1)
    
    # 测试调用
    print("\n=== 测试模型调用 ===")
    result = planner._call_model("请回复：测试成功")
    print(f"调用结果: {result[:200] if result else '无返回'}")
    
    if result:
        print("\n=== 测试生成核查方向 ===")
        directions = planner.plan_directions_with_llm(test_facts)
        print(f"生成方向数: {len(directions)}")
        for d in directions[:3]:
            print(f"- {d['title']} ({d['priority']})")
