# 司法冻结预警核查 Skill - 知识目录驱动版

## 核心改进

### 1. 知识目录驱动（Knowledge-Driven）

所有业务知识存储在 `knowledge/` 目录，通过 JSON 配置：

```
knowledge/
├── directions.json          # 核查方向定义（7个方向）
├── risk_rules.json         # 风险评分规则（8条规则）
├── tool_mapping.json       # 方向-工具映射
└── analysis_templates.json # 分析模板
```

**动态加载**：
- `KnowledgeLoader` 从 JSON 文件加载业务知识
- 修改配置无需重启服务
- 支持动态添加新方向

### 2. 条件触发（Conditional Triggering）

每个方向有 `trigger_conditions`，根据基础事实动态筛选：

```json
{
  "id": "core_account_check",
  "trigger_conditions": ["freeze_amount > 1000000"]
}
```

**优势**：
- 不同客户看到不同的核查方向
- 避免无关方向干扰
- 提高核查效率

### 3. 规则驱动评估（Rule-Based Assessment）

风险评估基于 `risk_rules.json` 中的规则：

```json
{
  "id": "core_account_frozen",
  "condition": "is_core_account == true",
  "score_delta": -20,
  "level": "high"
}
```

**优势**：
- 评估逻辑透明可解释
- 规则可动态调整
- 支持复杂条件组合

### 4. 工具映射（Tool Mapping）

每个方向映射到具体的工具调用：

```json
{
  "core_account_check": [
    {"tool": "mcp.account_service", "action": "get_account_profile"}
  ]
}
```

**优势**：
- 工具调用可配置
- 支持多种数据源
- 便于扩展新工具

---

## 对比：旧版 vs 新版

| 特性 | 旧版（硬编码） | 新版（知识目录驱动） |
|------|--------------|-------------------|
| 核查方向 | 4个，写死在代码中 | 7个，JSON 配置 |
| 方向筛选 | 无 | 基于条件动态筛选 |
| 风险规则 | 2条，代码逻辑 | 8条，JSON 配置 |
| 工具映射 | 无 | 完整映射配置 |
| 添加新方向 | 修改代码 | 修改 JSON |
| 业务知识 | 代码中 | 独立目录 |

---

## 快速测试

### 1. 启动服务

```bash
cd /Users/idf/.openclaw/workspace/skills/judicial-freeze-risk-skill
./start.sh
```

### 2. 测试 API

```bash
# 创建会话
curl http://localhost:8000/agent/handle -X POST \
  -H "Content-Type: application/json" \
  -d '{
    "action": "start",
    "form_data": {
      "customer_id": "C001",
      "alert_id": "A001",
      "freeze_amount": 5000000,
      "credit_balance": 15000000
    }
  }'

# 选择方向并执行
curl http://localhost:8000/agent/handle -X POST \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "xxx",
    "action": "select_directions",
    "form_data": {
      "selected_direction_ids": ["core_account_check", "execution_stage_check"]
    }
  }'

# 完成评估
curl http://localhost:8000/agent/handle -X POST \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "xxx",
    "action": "finalize"
  }'
```

### 3. 查看知识配置

```bash
# 获取所有方向
curl http://localhost:8000/knowledge/directions

# 获取风险规则
curl http://localhost:8000/knowledge/risk-rules
```

---

## 动态扩展示例

### 添加新核查方向

1. 编辑 `knowledge/directions.json`，添加：

```json
{
  "id": "related_party_check",
  "title": "核查关联方资金往来",
  "category": "related_party",
  "priority": "medium",
  "description": "分析客户与关联方的资金往来是否存在异常",
  "recommended": false,
  "trigger_conditions": ["credit_balance > 5000000"]
}
```

2. 编辑 `knowledge/tool_mapping.json`，添加工具映射：

```json
{
  "related_party_check": [
    {"tool": "mcp.related_party_service", "action": "get_related_party_transactions"}
  ]
}
```

3. 编辑 `knowledge/risk_rules.json`，添加风险规则：

```json
{
  "id": "abnormal_related_party",
  "name": "关联方资金往来异常",
  "condition": "related_party_amount > normal_range * 2",
  "score_delta": -10,
  "level": "medium"
}
```

4. **无需修改代码，重启服务即可生效**

---

## 与 OpenClaw 集成

### 调用方式

```java
// Java 后端直接调用 Skill HTTP 服务
@Autowired
private AgentClient agentClient;

// 创建会话
AgentResponse response = agentClient.sendToAgent(request);
```

### 未来扩展

可以改为通过 OpenClaw API 调用：

```
Java 后端 → OpenClaw API → Skill 执行 → 返回结果
```

这样 Skill 可以由 OpenClaw 直接管理，使用 OpenClaw 主模型进行 LLM 增强分析。

---

## 文件结构

```
judicial-freeze-risk-skill/
├── SKILL.md                    # 技能定义
├── agent_service.py           # FastAPI 服务
├── scripts/
│   └── skill_runner.py       # 核心执行器
├── knowledge/                 # 知识目录（核心）
│   ├── metadata.json
│   ├── directions.json        # 7个核查方向
│   ├── risk_rules.json       # 8条风险规则
│   ├── tool_mapping.json     # 工具映射
│   └── analysis_templates.json
├── start.sh                   # 启动脚本
├── stop.sh                    # 停止脚本
└── skill.log                  # 运行日志
```

---

✅ **重新设计完成！**
