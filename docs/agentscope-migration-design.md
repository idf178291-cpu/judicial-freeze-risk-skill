# AgentScope 迁移设计文档

## 1. 文档目标

本文档用于规划 `judicial-freeze-risk-skill` 从当前 OpenClaw 运行形态迁移到 AgentScope 运行形态时的技术方案。

迁移目标不是简单“换框架”，而是实现以下结果：

1. 前端仍可通过 HTTP 调用技能处理逻辑
2. 技能核心业务逻辑不依赖 OpenClaw
3. 会话状态、模型调用、工具调用可切换到 AgentScope 管理
4. 在迁移过程中尽量保持现有前后端契约稳定

## 2. 当前系统现状

### 2.1 当前运行形态

当前项目实际上包含两种运行模式：

1. **OpenClaw 原生入口**
   - 文件：`scripts/agent.py`
   - 特点：由 OpenClaw 直接加载/调用

2. **HTTP 服务入口**
   - 文件：`agent_service.py`
   - 特点：通过 FastAPI 暴露 `/agent/handle`
   - 前端和外部系统当前主要依赖这一层

### 2.2 当前核心模块

当前核心逻辑主要集中在 `scripts/skill_runner.py`：

- `KnowledgeLoader`
- `DirectionPlanner`
- `RiskRuleEngine`
- `SkillExecutor`

知识配置位于 `knowledge/`：

- `directions.json`
- `risk_rules.json`
- `tool_mapping.json`
- `analysis_templates.json`

### 2.3 当前主要耦合点

当前项目与 OpenClaw 的直接耦合主要体现在以下方面：

1. **模型调用耦合**
   - `scripts/llm_direction_planner.py` 直接读取 `~/.openclaw/openclaw.json`
   - 依赖 OpenClaw 主模型配置格式

2. **运行入口耦合**
   - `scripts/agent.py` 假设由 OpenClaw 通过 stdin 或参数调用

3. **会话状态耦合较弱但实现偏临时**
   - `SkillExecutor.session_store` 使用进程内字典
   - 暂未对接可恢复、可持久化的 session 管理

4. **前端协议为动作驱动而非消息驱动**
   - 现有 HTTP 协议是 `action + form_data + session_id`
   - 并不是聊天式 message 协议

## 3. 迁移目标与范围

### 3.1 本次迁移目标

本次迁移的目标是：

1. 将技能执行核心从 OpenClaw 解耦
2. 让 AgentScope 成为新的执行内核
3. 保留 HTTP 访问能力，供前端继续使用
4. 尽量保持现有前端页面和调用方式不变

### 3.2 本次不强制包含的内容

以下内容不建议在第一阶段同时改动：

1. 不强制把前端改造成聊天式 UI
2. 不强制把 `/agent/handle` 改造成纯 message 协议
3. 不强制立刻重写全部规则和知识配置
4. 不强制一开始就接入复杂多 Agent 协作

## 4. 迁移原则

### 4.1 契约稳定优先

前端已依赖当前 HTTP 契约，因此第一阶段应保持以下接口语义兼容：

- `POST /agent/handle`
- `action`
- `session_id`
- `form_data`
- `payload`

### 4.2 先解耦，再替换

优先把“业务逻辑”和“框架/运行时逻辑”拆开，再替换 OpenClaw 相关能力为 AgentScope 能力。

### 4.3 保留双运行模式一段时间

在迁移过程中，建议短期内保留：

- `legacy_openclaw`
- `http_service`
- `agentscope_runtime`

避免一次性替换造成联调中断。

## 5. 目标架构

### 5.1 目标分层

建议将项目重构为四层：

```text
frontend / external caller
        |
        v
HTTP Adapter (FastAPI)
        |
        v
Application Layer (WorkflowService / Use Cases)
        |
        v
Domain Layer (Planner / Rule Engine / Knowledge / Execution)
        |
        +--> Model Adapter
        +--> Session Adapter
        +--> Tool Adapter
```

### 5.2 各层职责

#### 1) HTTP Adapter

职责：

- 接收前端请求
- 校验请求参数
- 将 HTTP 请求转为应用层命令
- 将应用层结果包装为前端兼容响应

建议保留文件：

- `agent_service.py`

后续可重构为：

- `adapters/http/app.py`
- `adapters/http/schemas.py`
- `adapters/http/routes.py`

#### 2) Application Layer

职责：

- 编排完整业务流程
- 处理 `start` / `select_directions` / `finalize` / `request_next_directions`
- 调用领域对象与外部适配器
- 管理用例级状态变化

建议新增：

- `application/workflow_service.py`
- `application/commands.py`
- `application/dto.py`

#### 3) Domain Layer

职责：

- 加载知识配置
- 规划核查方向
- 执行方向核查
- 规则评估风险
- 生成结构化业务结果

建议迁移/拆分：

- `domain/knowledge_loader.py`
- `domain/direction_planner.py`
- `domain/risk_rule_engine.py`
- `domain/direction_executor.py`

#### 4) Adapter Layer

职责：

- 对接具体框架或外部能力
- 屏蔽 OpenClaw 与 AgentScope 的实现差异

建议包含：

- `adapters/model/openclaw_model.py`
- `adapters/model/agentscope_model.py`
- `adapters/session/memory_session.py`
- `adapters/session/json_session.py`
- `adapters/session/agentscope_session.py`
- `adapters/tool/mock_tools.py`

## 6. AgentScope 迁移方案

### 6.1 推荐迁移策略

推荐采用以下策略：

**前端不直接感知 AgentScope，HTTP 层后面接 AgentScope。**

即：

```text
Vue/前端 -> FastAPI(/agent/handle) -> WorkflowService -> AgentScope runtime
```

这样做的好处：

1. 前端几乎无需重写
2. 后端可渐进迁移
3. 便于在迁移期同时兼容旧逻辑和新逻辑

### 6.2 AgentScope 在本项目中的角色

在本项目中，AgentScope 建议承担三类能力：

1. **模型调用管理**
   - 替代当前手写 OpenAI/OpenClaw 风格请求

2. **会话状态管理**
   - 替代进程内 `session_store`
   - 支持状态保存/恢复

3. **工具与技能组织**
   - 将方向规划、补充推荐、外部核查工具接入 Toolkit/Skill

### 6.3 不建议一开始就做的 AgentScope 用法

第一阶段不建议把整个业务都塞进一个“自由对话 Agent”里。  
这个技能本质上是一个**结构化流程型应用**，更适合：

- 应用层负责确定步骤
- AgentScope 负责模型、状态、工具

而不是完全放给 ReAct 自由规划。

## 7. 需要修改的模块

### 7.1 LLM 调用层

#### 当前问题

`scripts/llm_direction_planner.py` 直接：

- 读取 OpenClaw 配置
- 解析 provider/model
- 直接请求 `/chat/completions`

这使该模块无法脱离 OpenClaw 环境运行。

#### 改造方案

抽象统一接口：

```python
class LLMClient:
    def generate_json(self, system_prompt: str, user_prompt: str) -> str:
        ...
```

实现两套适配器：

1. `OpenClawLLMClient`
2. `AgentScopeLLMClient`

后续 `LLMDirectionPlanner` 只依赖 `LLMClient`，不再依赖 OpenClaw 配置文件。

#### 迁移结果

- `DirectionPlanner` 保持不变或少量调整
- `LLMDirectionPlanner` 从“OpenClaw 专用模块”变为“框架无关模块”

### 7.2 会话管理层

#### 当前问题

`SkillExecutor.session_store` 是进程内字典：

- 服务重启丢失
- 多实例不可用
- 不利于异步/并发扩展

#### 改造方案

抽象统一接口：

```python
class SessionRepository:
    def load(self, session_id: str) -> dict | None:
        ...

    def save(self, session_id: str, state: dict) -> None:
        ...
```

第一阶段实现：

1. `InMemorySessionRepository`
2. `FileSessionRepository`

第二阶段接 AgentScope：

3. `AgentScopeSessionRepository`

其中 `AgentScopeSessionRepository` 可以基于 AgentScope 的 `StateModule` 与 `JSONSession` 或自定义 `SessionBase` 封装。

### 7.3 Skill 执行器

#### 当前问题

`SkillExecutor` 既管理流程，又管理存储，又处理具体执行细节，职责偏重。

#### 改造方案

将 `SkillExecutor` 拆成：

1. `WorkflowService`
   - 负责流程动作分发

2. `DirectionExecutionService`
   - 负责执行核查方向

3. `RiskAssessmentService`
   - 负责风险评估

4. `SessionRepository`
   - 负责状态存取

### 7.4 OpenClaw 原生入口

#### 当前问题

`scripts/agent.py` 是 OpenClaw 特有入口。

#### 改造方案

迁移期间保留，但降级为兼容层：

- `legacy/openclaw_agent.py`

它只做：

1. 解析 OpenClaw 输入
2. 调用统一 `WorkflowService`
3. 输出标准响应

这样未来即使完全迁出 OpenClaw，也不会影响核心逻辑。

### 7.5 HTTP 接口层

#### 当前问题

当前 `agent_service.py` 直接持有全局 `executor`，结构简单但不利于扩展。

#### 改造方案

改为依赖注入：

```python
app -> route -> workflow_service
                 -> session_repo
                 -> llm_client
```

这样可以通过配置切换运行时：

- `runtime=openclaw`
- `runtime=agentscope`

## 8. 前端兼容设计

### 8.1 当前前端调用方式

当前前端是基于动作式协议：

- `start`
- `select_directions`
- `request_next_directions`
- `finalize`

返回结构依赖：

- `session_id`
- `step`
- `type`
- `message`
- `actions`
- `payload`

### 8.2 第一阶段兼容策略

第一阶段保持完全兼容：

#### 请求

```json
{
  "session_id": "xxx",
  "action": "start",
  "context": {},
  "form_data": {}
}
```

#### 响应

```json
{
  "session_id": "xxx",
  "step": 1,
  "type": "direction_planning",
  "message": "请选择需要核查的方向",
  "actions": ["select_directions", "add_custom_direction"],
  "payload": {}
}
```

也就是说：

- **前端无需知道 AgentScope**
- **前端无需知道底层 Agent 如何运行**

### 8.3 第二阶段可选演进

后续如果需要“前端消息通过 HTTP 驱动技能”，可以新增消息式接口，而不是直接替换动作接口。

建议新增：

- `POST /agent/message`

请求示例：

```json
{
  "session_id": "xxx",
  "message": "开始核查这个客户的司法冻结风险"
}
```

后端职责：

1. 做意图识别
2. 将 message 映射到应用动作
3. 仍然复用 `WorkflowService`

这样能做到：

- 动作式协议继续服务现有前端
- 消息式协议服务未来新前端或 Agent 对话入口

## 9. 推荐目录重构

建议目录演进为：

```text
judicial-freeze-risk-skill/
├── agent_service.py
├── knowledge/
├── docs/
│   └── agentscope-migration-design.md
├── application/
│   ├── workflow_service.py
│   ├── commands.py
│   └── dto.py
├── domain/
│   ├── knowledge_loader.py
│   ├── direction_planner.py
│   ├── llm_direction_planner.py
│   ├── direction_executor.py
│   └── risk_rule_engine.py
├── adapters/
│   ├── http/
│   ├── model/
│   │   ├── base.py
│   │   ├── openclaw_model.py
│   │   └── agentscope_model.py
│   ├── session/
│   │   ├── base.py
│   │   ├── memory_session.py
│   │   ├── file_session.py
│   │   └── agentscope_session.py
│   └── tool/
├── legacy/
│   └── openclaw_agent.py
└── scripts/
```

说明：

- `scripts/` 后续主要保留测试脚本与启动脚本
- 真正的业务模块逐步从 `scripts/` 移到分层目录

## 10. 实施步骤

### 阶段 1：先做解耦

目标：不引入 AgentScope，也先把项目整理成可迁移结构。

任务：

1. 抽出 `SessionRepository`
2. 抽出 `LLMClient`
3. 拆分 `SkillExecutor`
4. 保持 `/agent/handle` 协议不变

交付标准：

- 现有前端可继续调用
- OpenClaw 仍可运行
- 核心逻辑不再直接读 OpenClaw 配置文件

### 阶段 2：接入 AgentScope 模型与状态

目标：在不改前端的前提下，把底层执行切到 AgentScope。

任务：

1. 增加 `AgentScopeLLMClient`
2. 增加 `AgentScopeSessionRepository`
3. 将方向规划与补充推荐迁移到 AgentScope 管理的模型调用
4. 增加运行时配置项

交付标准：

- `runtime=agentscope` 可工作
- `/agent/handle` 响应保持兼容
- 服务重启后 session 可恢复

### 阶段 3：灰度与兼容期

目标：双栈运行，验证 AgentScope 方案稳定。

任务：

1. 保留 OpenClaw 兼容入口
2. 对比两套运行时输出差异
3. 补齐日志、错误处理、超时策略

交付标准：

- 至少一个完整业务流程在 AgentScope 下稳定跑通
- 与旧版结果差异可解释

### 阶段 4：可选消息化升级

目标：支持前端通过消息驱动技能，而不只是动作驱动。

任务：

1. 新增 `/agent/message`
2. 建立意图到动作的映射层
3. 评估是否需要 AgentScope ReAct Agent 或 Workflow

交付标准：

- 同一套核心流程同时支持动作式和消息式入口

## 11. 风险与注意事项

### 11.1 最大风险：把流程型系统误改成自由对话系统

当前技能是典型的结构化流程：

- 启动
- 选方向
- 执行
- 评估
- 补充方向

如果过早改成“用户说一句话，Agent 自己想怎么办”，会带来：

- 行为不可预测
- 结果不稳定
- 前端契约难以保持

因此应保留显式流程控制。

### 11.2 第二风险：会话语义变化

当前前端强依赖 `session_id` 和步骤状态。  
迁移到 AgentScope 时，必须确保：

- session 可恢复
- step 仍可对外返回
- 前端依赖字段不丢失

### 11.3 第三风险：模型输出不稳定

LLM 生成方向和补充方向时，可能出现：

- JSON 不合法
- 字段缺失
- 方向重复

因此无论底层是否迁到 AgentScope，都要保留：

1. 输出清洗
2. JSON 解析校验
3. 回退到规则方向

## 12. 结论

本项目迁移到 AgentScope 时，**核心不是改前端，而是把后端运行时从 OpenClaw 依赖中解耦出来**。

最推荐的迁移路线是：

1. 保留 HTTP 接口
2. 抽象模型与会话适配层
3. 用 AgentScope 替换底层模型和状态管理
4. 在稳定后再考虑消息式前端入口

这样可以在控制改动面的同时，最大限度复用现有：

- 前端页面
- HTTP 协议
- 知识配置
- 风险规则
- 业务流程

---

## 13. 后续建议

下一步建议补两份文档：

1. **模块重构任务拆解**
   - 按文件列出每一步怎么改

2. **HTTP 契约说明**
   - 固化 `/agent/handle` 的请求/响应 schema

这样后续实施时会更顺，前后端联调也更稳。
