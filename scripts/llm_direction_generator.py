#!/usr/bin/env python3
"""
LLM 方向生成器 - 基于大模型动态生成核查方向建议

特性：
1. 根据案件具体情况生成个性化核查方向
2. 结合 JSON 配置的基础方向，提供智能补充
3. 支持动态调整方向优先级和描述
"""

import json
import os
from typing import Dict, Any, List, Optional
from pathlib import Path


class LLMDirectionGenerator:
    """LLM 驱动的核查方向生成器"""
    
    def __init__(self, api_key: Optional[str] = None, api_base: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.api_base = api_base or os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
        self.model = os.getenv("LLM_MODEL", "gpt-4")
    
    def generate_directions(self, base_facts: Dict[str, Any], 
                           existing_directions: List[Dict[str, Any]],
                           context: Optional[str] = None) -> Dict[str, Any]:
        """
        基于大模型生成核查方向建议
        
        Args:
            base_facts: 案件基础事实
            existing_directions: 已有方向（来自JSON配置）
            context: 额外上下文信息
            
        Returns:
            {
                "llm_suggested_directions": [...],  # LLM建议的新方向
                "enhanced_directions": [...],       # 增强后的所有方向
                "reasoning": "..."                  # LLM推理说明
            }
        """
        # 构建 Prompt
        prompt = self._build_prompt(base_facts, existing_directions, context)
        
        # 调用 LLM
        llm_response = self._call_llm(prompt)
        
        # 解析响应
        return self._parse_llm_response(llm_response, existing_directions)
    
    def _build_prompt(self, base_facts: Dict[str, Any], 
                     existing_directions: List[Dict[str, Any]],
                     context: Optional[str]) -> str:
        """构建 LLM Prompt"""
        
        directions_text = json.dumps(existing_directions, ensure_ascii=False, indent=2)
        
        prompt = f"""你是一位专业的银行信贷风险分析师，擅长司法冻结风险核查。

【案件基础事实】
{json.dumps(base_facts, ensure_ascii=False, indent=2)}

【已有核查方向】
{directions_text}

{f'【额外上下文】\n{context}\n' if context else ''}

【任务】
基于以上信息，请：

1. **分析案件特点**：识别该案件的关键风险点和需要特别关注的方面

2. **建议新的核查方向**：根据案件具体情况，建议 2-4 个新的核查方向（不要与已有方向重复）
   每个方向需要包含：
   - id: 唯一标识（小写+下划线）
   - title: 方向标题（简洁明了）
   - category: 分类（如 account_impact, litigation_stage, repayment, cashflow, guarantee, industry, custom）
   - priority: 优先级（high/medium/low）
   - description: 详细描述（说明核查内容和目的）
   - recommended: 是否推荐（true/false）
   - trigger_conditions: 触发条件（可选，如 ["freeze_amount > 5000000"]）

3. **调整优先级**：如有必要，调整已有方向的优先级

4. **提供推理说明**：简要说明为什么建议这些方向

请按以下 JSON 格式返回：

```json
{{
  "llm_suggested_directions": [
    {{
      "id": "example_custom_check",
      "title": "示例：核查XX情况",
      "category": "custom",
      "priority": "high",
      "description": "详细描述...",
      "recommended": true,
      "trigger_conditions": []
    }}
  ],
  "priority_adjustments": [
    {{"direction_id": "core_account_check", "new_priority": "high"}}
  ],
  "reasoning": "基于案件特点..."
}}
```

注意：
- 只返回 JSON，不要其他内容
- 确保 JSON 格式正确
- 新方向的 id 不要与已有方向重复
"""
        return prompt
    
    def _call_llm(self, prompt: str) -> str:
        """调用 LLM API"""
        try:
            # 尝试使用 OpenAI SDK
            import openai
            client = openai.OpenAI(api_key=self.api_key, base_url=self.api_base)
            
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个专业的银行信贷风险分析助手，擅长司法冻结风险核查。请严格按照要求的 JSON 格式返回结果。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2000
            )
            
            return response.choices[0].message.content
            
        except ImportError:
            # 如果没有 openai SDK，使用 requests
            return self._call_llm_with_requests(prompt)
    
    def _call_llm_with_requests(self, prompt: str) -> str:
        """使用 requests 调用 LLM API"""
        import requests
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你是一个专业的银行信贷风险分析助手，擅长司法冻结风险核查。请严格按照要求的 JSON 格式返回结果。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 2000
        }
        
        response = requests.post(
            f"{self.api_base}/chat/completions",
            headers=headers,
            json=payload,
            timeout=60
        )
        
        response.raise_for_status()
        result = response.json()
        
        return result["choices"][0]["message"]["content"]
    
    def _parse_llm_response(self, llm_response: str, 
                           existing_directions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """解析 LLM 响应"""
        
        # 提取 JSON
        json_str = self._extract_json(llm_response)
        
        try:
            parsed = json.loads(json_str)
        except json.JSONDecodeError:
            # 如果解析失败，返回空结果
            return {
                "llm_suggested_directions": [],
                "enhanced_directions": existing_directions,
                "reasoning": "LLM 响应解析失败，使用默认方向"
            }
        
        llm_suggested = parsed.get("llm_suggested_directions", [])
        priority_adjustments = parsed.get("priority_adjustments", [])
        reasoning = parsed.get("reasoning", "")
        
        # 应用优先级调整
        enhanced_directions = self._apply_priority_adjustments(
            existing_directions, priority_adjustments
        )
        
        # 合并方向
        all_directions = enhanced_directions + llm_suggested
        
        return {
            "llm_suggested_directions": llm_suggested,
            "enhanced_directions": all_directions,
            "reasoning": reasoning
        }
    
    def _extract_json(self, text: str) -> str:
        """从文本中提取 JSON"""
        # 尝试找到 JSON 代码块
        import re
        
        # 匹配 ```json ... ``` 格式
        match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
        if match:
            return match.group(1)
        
        # 匹配 ``` ... ``` 格式
        match = re.search(r'```\s*(.*?)\s*```', text, re.DOTALL)
        if match:
            return match.group(1)
        
        # 尝试直接解析整个文本
        return text.strip()
    
    def _apply_priority_adjustments(self, directions: List[Dict[str, Any]], 
                                    adjustments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """应用优先级调整"""
        adjustment_map = {adj["direction_id"]: adj["new_priority"] for adj in adjustments}
        
        for direction in directions:
            if direction["id"] in adjustment_map:
                direction["priority"] = adjustment_map[direction["id"]]
        
        return directions


class HybridDirectionPlanner:
    """混合方向规划器 - 结合 JSON 配置和 LLM 生成"""
    
    def __init__(self, knowledge_loader, use_llm: bool = True, 
                 api_key: Optional[str] = None, api_base: Optional[str] = None):
        self.knowledge_loader = knowledge_loader
        self.use_llm = use_llm
        self.llm_generator = LLMDirectionGenerator(api_key, api_base) if use_llm else None
    
    def plan_directions(self, base_facts: Dict[str, Any], 
                       context: Optional[str] = None) -> Dict[str, Any]:
        """
        规划核查方向（混合模式）
        
        Returns:
            {
                "directions": [...],           # 最终方向列表
                "llm_suggested": [...],        # LLM建议的方向
                "reasoning": "...",            # LLM推理说明
                "source": "hybrid"             # 来源标识
            }
        """
        # 1. 从 JSON 配置加载基础方向
        base_directions = self.knowledge_loader.load_directions()
        
        # 2. 根据触发条件筛选
        filtered = self._filter_by_conditions(base_directions, base_facts)
        
        # 3. 如果启用 LLM，生成增强方向
        if self.use_llm and self.llm_generator:
            try:
                llm_result = self.llm_generator.generate_directions(
                    base_facts, filtered, context
                )
                
                all_directions = llm_result["enhanced_directions"]
                llm_suggested = llm_result["llm_suggested_directions"]
                reasoning = llm_result["reasoning"]
                
                # 重新排序
                sorted_directions = self._sort_by_priority(all_directions)
                
                return {
                    "directions": sorted_directions,
                    "llm_suggested": llm_suggested,
                    "reasoning": reasoning,
                    "source": "hybrid"
                }
                
            except Exception as e:
                # LLM 调用失败，回退到基础方向
                return {
                    "directions": self._sort_by_priority(filtered),
                    "llm_suggested": [],
                    "reasoning": f"LLM 调用失败 ({str(e)})，使用基础方向",
                    "source": "fallback"
                }
        
        # 不使用 LLM，返回基础方向
        return {
            "directions": self._sort_by_priority(filtered),
            "llm_suggested": [],
            "reasoning": "使用 JSON 配置的基础方向",
            "source": "config_only"
        }
    
    def _filter_by_conditions(self, directions: List[Dict[str, Any]], 
                             base_facts: Dict[str, Any]) -> List[Dict[str, Any]]:
        """根据触发条件筛选方向"""
        result = []
        for d in directions:
            conditions = d.get("trigger_conditions", [])
            if self._eval_conditions(conditions, base_facts):
                result.append(d)
        return result
    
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


def test_llm_generator():
    """测试 LLM 方向生成器"""
    # 基础事实
    base_facts = {
        "customer_name": "XX制造有限公司",
        "freeze_amount": 5000000,
        "credit_balance": 15000000,
        "freeze_ratio": 0.3333,
        "customer_type": "manufacturing",
        "industry": "装备制造"
    }
    
    # 已有方向
    existing_directions = [
        {
            "id": "core_account_check",
            "title": "核查冻结账户是否为核心结算账户",
            "category": "account_impact",
            "priority": "high",
            "description": "判断冻结账户是否承担主要收付款功能",
            "recommended": True,
            "trigger_conditions": ["freeze_amount > 1000000"]
        }
    ]
    
    # 创建生成器
    generator = LLMDirectionGenerator()
    
    # 生成方向
    result = generator.generate_directions(base_facts, existing_directions)
    
    print("=== LLM 生成结果 ===")
    print(f"推理说明: {result['reasoning']}")
    print(f"\nLLM 建议方向 ({len(result['llm_suggested_directions'])} 个):")
    for d in result['llm_suggested_directions']:
        print(f"  - {d['title']} (优先级: {d['priority']})")
    
    print(f"\n增强后方向 ({len(result['enhanced_directions'])} 个):")
    for d in result['enhanced_directions']:
        print(f"  - {d['title']} (优先级: {d['priority']})")


if __name__ == "__main__":
    test_llm_generator()
