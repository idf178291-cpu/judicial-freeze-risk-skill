---
name: judicial-freeze-risk-skill
description: |
  司法冻结预警核查 Skill。基于知识目录 + LLM 驱动的动态风险核查技能。
  支持 LLM 根据案件特征动态生成核查方向，同时保留规则筛选作为回退。
  当用户需要进行司法冻结风险核查、预警分析时触发此 Skill。
---

# 司法冻结预警核查 Skill（知识目录 + LLM 驱动版）

## 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│  Skill 执行流程                                              │
├─────────────────────────────────────────────────────────────┤
│  1. 加载知识目录 (knowledge/)                                  │
│     - directions.json     - 核查方向定义（基础模板）          │
│     - risk_rules.json     - 风险评分规则                      │
│     - tool_mapping.json   - 工具映射                          │
│     - analysis_templates.json - 分析模板                      │
│                                                              │
│  2. 方向规划 (DirectionPlanner)                               │
│     ├─ LLM 生成: 根据案件特征动态生成个性化方向              │
│     ├─ 规则筛选: 根据 trigger_conditions 筛选基础方向        │
│     └─ 合并排序: 去重并按优先级排序                          │
│                                                              │
│  3. 核查执行 (Executor)                                       │
│     - 根据 tool_mapping 调用对应工具                        │
│     - 收集核查发现                                            │
│                                                              │
│  4. 风险评估 (RiskRuleEngine)                                 │
│     - 应用 risk_rules.json 中的规则                         │
│     - 支持 LLM 增强分析（可选）                              │
└─────────────────────────────────────────────────────────────┘
```

## 知识目录结构

```
knowledge/
├── metadata.json              # 技能元数据
├── directions.json            # 核查方向定义
├── risk_rules.json           # 风险评分规则
├── tool_mapping.json         # 方向-工具映射
└── analysis_templates.json   # 分析模板
```

### directions.json 示例

```json
{
  "directions": [
    {
      "id": "core_account_check",
      "title": "核查冻结账户是否为核心结算账户",
      "category": "account_impact",
      "priority": "high",
      "description": "判断冻结账户是否承担主要收付款功能",
      "recommended": true,
      "trigger_conditions": ["freeze_amount > 1000000"]
    },
    {
      "id": "freeze_history_check",
      "title": "核查近6个月是否存在多次冻结",
      "category": "history",
      "priority": "high",
      "description": "识别冻结是否具有持续性",
      "recommended": true,
      "trigger_conditions": []
    }
  ]
}
```

### risk_rules.json 示例

```json
{
  "rules": [
    {
      "id": "core_account_frozen",
      "name": "核心账户被冻结",
      "condition": "is_core_account == true",
      "score_delta": -20,
      "level": "high"
    },
    {
      "id": "execution_stage",
      "name": "案件已进入执行阶段",
      "condition": "is_execution == true",
      "score_delta": -15,
      "level": "high"
    }
  ],
  "base_score": 75,
  "thresholds": {
    "high": 60,
    "medium": 80
  }
}
```

### tool_mapping.json 示例

```json
{
  "tool_mapping": {
    "core_account_check": [
      {"tool": "mcp.account_service", "action": "get_account_profile"}
    ],
    "freeze_history_check": [
      {"tool": "mcp.freeze_service", "action": "get_freeze_history"}
    ]
  }
}
```

## 核心组件

### 1. KnowledgeLoader（知识加载器）

```python
class KnowledgeLoader:
    def __init__(self, knowledge_dir: str):
        self.knowledge_dir = Path(knowledge_dir)
    
    def load_directions(self) -> List[Dict]:
        """加载核查方向定义"""
        return self._load_json("directions.json").get("directions", [])
    
    def load_risk_rules(self) -> Dict:
        """加载风险评分规则"""
        return self._load_json("risk_rules.json")
    
    def load_tool_mapping(self) -> Dict:
        """加载工具映射"""
        return self._load_json("tool_mapping.json").get("tool_mapping", {})
    
    def get_tools_for_direction(self, direction_id: str) -> List[Dict]:
        """获取方向对应的工具列表"""
        return self.load_tool_mapping().get(direction_id, [])
```

### 2. DirectionPlanner（方向规划器）

```python
class DirectionPlanner:
    def __init__(self, knowledge_loader: KnowledgeLoader):
        self.knowledge_loader = knowledge_loader
    
    def plan_directions(self, base_facts: Dict) -> List[Dict]:
        """
        根据基础事实动态规划核查方向
        
        1. 加载所有方向定义
        2. 根据 trigger_conditions 筛选
        3. 按优先级排序
        4. 返回推荐方向列表
        """
        directions = self.knowledge_loader.load_directions()
        
        # 筛选满足触发条件的方向
        filtered = []
        for d in directions:
            conditions = d.get("trigger_conditions", [])
            if self._eval_conditions(conditions, base_facts):
                filtered.append(d)
        
        # 按优先级排序
        return self._sort_by_priority(filtered)
    
    def _eval_conditions(self, conditions: List[str], context: Dict) -> bool:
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
```

## 核心组件

### 1. LLMDirectionPlanner（LLM 方向规划器）

```python
class LLMDirectionPlanner:
    """LLM 驱动的方向规划器 - 动态生成核查方向"""
    
    def plan_directions_with_llm(self, base_facts, existing_directions=None):
        """
        使用 LLM 动态生成核查方向建议
        
        1. 构建包含案件信息的 Prompt
        2. 调用 LLM API 生成个性化方向
        3. 解析并验证返回的 JSON
        4. 与规则方向合并去重
        """
        prompt = self._build_direction_planning_prompt(base_facts, existing_directions)
        llm_response = self._call_llm(prompt)
        directions = self._parse_llm_directions(llm_response)
        return directions
```

**Prompt 设计：**
- 案件基础事实（客户名称、冻结金额、授信余额等）
- 参考方向模板（可选）
- 明确的输出格式要求（JSON 数组）
- 生成理由说明（为什么这个方向重要）

### 2. DirectionPlanner（方向规划器）

```python
class DirectionPlanner:
    """方向规划器 - 支持 LLM + 规则混合模式"""
    
    def plan_directions(self, base_facts):
        """
        根据基础事实动态规划核查方向
        
        策略：
        1. 使用 LLM 生成个性化方向（如果启用）
        2. 使用规则筛选基础方向
        3. 合并去重并按优先级排序
        """
        base_directions = self.knowledge_loader.load_directions()
        
        # 规则筛选
        rule_filtered = [d for d in base_directions 
                        if self._eval_conditions(d.get("trigger_conditions", []), base_facts)]
        
        if self.use_llm:
            try:
                llm_directions = self.llm_planner.plan_directions_with_llm(base_facts, base_directions)
                return self.llm_planner.merge_directions(llm_directions, rule_filtered)
            except:
                return rule_filtered  # LLM 失败时回退到规则
        
        return rule_filtered
```

```python
class RiskRuleEngine:
    def __init__(self, knowledge_loader: KnowledgeLoader):
        self.knowledge_loader = knowledge_loader
    
    def assess_risk(self, base_facts: Dict, findings: List[Dict]) -> Dict:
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
        
        score = base_score
        matched_rules = []
        
        for rule in rules:
            if self._eval_rule(rule, base_facts, findings):
                score += rule.get("score_delta", 0)
                matched_rules.append(rule)
        
        # 确定风险等级
        thresholds = rules_config.get("thresholds", {})
        risk_level = self._determine_level(score, thresholds)
        
        return {
            "score": score,
            "risk_level": risk_level,
            "matched_rules": matched_rules,
            "suggestions": self._generate_suggestions(risk_level)
        }
```

## 工作流程

### Step 1: 启动会话

```python
def handle_start(request):
    # 1. 加载知识目录
    knowledge_loader = KnowledgeLoader("knowledge/")
    
    # 2. 初始化基础事实
    base_facts = initialize_base_facts(request.form_data)
    
    # 3. 规划核查方向
    planner = DirectionPlanner(knowledge_loader)
    directions = planner.plan_directions(base_facts)
    
    return {
        "type": "direction_planning",
        "payload": {
            "base_facts": base_facts,
            "directions": directions  # 动态生成，非硬编码
        }
    }
```

### Step 2: 选择并执行方向

```python
def handle_select_directions(request):
    # 1. 获取已选择的方向
    selected_ids = request.form_data.get("selected_direction_ids", [])
    
    # 2. 加载知识目录
    knowledge_loader = KnowledgeLoader("knowledge/")
    
    # 3. 执行每个方向的核查
    findings = []
    for direction_id in selected_ids:
        # 获取方向对应的工具
        tools = knowledge_loader.get_tools_for_direction(direction_id)
        
        # 执行工具调用（模拟或真实）
        result = execute_tools(tools)
        
        # 构建发现
        finding = build_finding(direction_id, result)
        findings.append(finding)
    
    return {
        "type": "finding_summary",
        "payload": {"findings": findings}
    }
```

### Step 3: 完成评估

```python
def handle_finalize(request):
    # 1. 加载知识目录
    knowledge_loader = KnowledgeLoader("knowledge/")
    
    # 2. 应用风险规则
    engine = RiskRuleEngine(knowledge_loader)
    assessment = engine.assess_risk(base_facts, findings)
    
    # 3. 可选：使用 LLM 增强分析
    if use_llm:
        llm_result = call_llm_for_analysis(base_facts, findings)
        assessment["llm_analysis"] = llm_result
    
    return {
        "type": "risk_check_result",
        "payload": assessment
    }
```

## 动态扩展机制

### 添加新的核查方向

1. 在 `knowledge/directions.json` 中添加方向定义
2. 在 `knowledge/tool_mapping.json` 中添加工具映射
3. 在 `knowledge/risk_rules.json` 中添加相关规则
4. **无需修改代码**

### 示例：添加"担保情况核查"方向

```json
// knowledge/directions.json
{
  "id": "guarantee_check",
  "title": "核查客户对外担保情况",
  "category": "guarantee",
  "priority": "medium",
  "description": "分析客户是否存在大额对外担保",
  "recommended": false,
  "trigger_conditions": ["credit_balance > 10000000"]
}

// knowledge/tool_mapping.json
{
  "guarantee_check": [
    {"tool": "mcp.guarantee_service", "action": "get_guarantee_list"}
  ]
}

// knowledge/risk_rules.json
{
  "id": "large_guarantee",
  "name": "存在大额对外担保",
  "condition": "total_guarantee_amount > credit_balance * 0.5",
  "score_delta": -10,
  "level": "medium"
}
```

## 与 OpenClaw 集成

### 模型调用方式

在 `finalize` 步骤，可以选择：

1. **纯规则评估** - 仅使用 risk_rules.json 中的规则
2. **LLM 增强** - 在规则基础上，调用 OpenClaw 主模型进行深度分析

```python
# 构建 LLM Prompt
prompt = f"""
基于以下信息，请进行专业的风险评估：

【规则评估结果】
- 风险等级: {assessment['risk_level']}
- 综合得分: {assessment['score']}
- 触发规则: {assessment['matched_rules']}

【核查发现】
{findings}

请提供：
1. 深度风险分析
2. 具体处置建议
3. 需要关注的要点
"""

# 调用 OpenClaw 主模型（通过 Java 后端或内置机制）
llm_analysis = call_openclaw_model(prompt)
```

## 优势

1. **LLM 智能生成** - 根据案件特征动态生成个性化核查方向
2. **混合模式** - LLM 生成 + 规则筛选，兼顾智能与可控
3. **完全配置化** - 业务知识通过 JSON 配置，无需修改代码
4. **动态扩展** - 添加新方向只需修改配置文件
5. **条件触发** - 方向根据基础事实动态筛选
6. **规则驱动** - 风险评估基于明确的规则
7. **失败回退** - LLM 失败时自动回退到规则模式

## 文件结构

```
judicial-freeze-risk-skill/
├── SKILL.md                    # 技能定义
├── agent_service.py           # FastAPI 服务
├── scripts/
│   ├── skill_runner.py        # 执行入口
│   └── llm_direction_planner.py  # LLM 方向规划器
├── knowledge/                  # 知识目录（核心）
│   ├── metadata.json
│   ├── directions.json        # 核查方向（基础模板）
│   ├── risk_rules.json       # 风险规则
│   ├── tool_mapping.json     # 工具映射
│   └── analysis_templates.json
└── tests/                      # 测试
```

## 使用说明

### 启用 LLM 方向生成（默认）

```bash
# 通过环境变量配置 LLM API
export OPENAI_API_KEY="your-api-key"
export OPENAI_API_BASE="https://api.openai.com/v1"

# 启动服务
python agent_service.py
```

### 禁用 LLM（纯规则模式）

```bash
# 命令行方式
python scripts/skill_runner.py --no-llm

# 或在代码中
executor = SkillExecutor(use_llm=False)
```

### API 调用示例

```bash
# 启动会话（自动使用 LLM 生成方向）
curl -X POST http://localhost:8000/agent/handle \
  -H "Content-Type: application/json" \
  -d '{
    "action": "start",
    "form_data": {
      "customer_name": "XX制造有限公司",
      "freeze_amount": 8000000,
      "credit_balance": 20000000,
      "freeze_ratio": 0.4,
      "industry": "机械制造",
      "case_type": "合同纠纷"
    }
  }'

# 响应包含 LLM 生成的个性化方向
{
  "type": "direction_planning",
  "payload": {
    "directions": [...],
    "llm_generated_count": 4,
    "rule_based_count": 3,
    "generation_method": "llm"
  }
}
```

### 测试 LLM 方向生成

```bash
curl -X POST http://localhost:8000/test/llm-directions \
  -H "Content-Type: application/json" \
  -d '{
    "customer_name": "XX制造有限公司",
    "freeze_amount": 8000000,
    "credit_balance": 20000000,
    "freeze_ratio": 0.4,
    "industry": "机械制造",
    "case_type": "合同纠纷"
  }'
```
