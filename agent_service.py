#!/usr/bin/env python3
"""
司法冻结预警核查 Skill - FastAPI 服务版

支持通过 HTTP API 调用，便于 Java 后端集成
"""

import sys
import os

# 添加 scripts 目录到路径
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SCRIPT_DIR, "scripts"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import uvicorn

from skill_runner import SkillExecutor

app = FastAPI(title="司法冻结预警核查 Skill")

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化执行器（默认启用 LLM）
executor = SkillExecutor(knowledge_dir=None, use_llm=True)


class AgentRequest(BaseModel):
    session_id: str = ""
    action: str
    context: Dict[str, Any] = {}
    form_data: Optional[Dict[str, Any]] = None


class AgentResponse(BaseModel):
    session_id: str
    step: int
    type: str
    message: str
    actions: List[str]
    payload: Dict[str, Any]
    context_update: Optional[Dict[str, Any]] = None


@app.post("/agent/handle", response_model=AgentResponse)
async def handle_agent(request: AgentRequest) -> AgentResponse:
    """处理 Agent 请求"""
    try:
        # 转换为字典
        request_dict = {
            "session_id": request.session_id,
            "action": request.action,
            "context": request.context,
            "form_data": request.form_data or {}
        }
        
        # 调用执行器
        response = executor.handle(request_dict)
        
        # 转换为 Pydantic 模型
        return AgentResponse(
            session_id=response.get("session_id", ""),
            step=response.get("step", 0),
            type=response.get("type", ""),
            message=response.get("message", ""),
            actions=response.get("actions", []),
            payload=response.get("payload", {}),
            context_update=response.get("context_update")
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "skill": "judicial-freeze-risk-skill",
        "llm_enabled": executor.use_llm
    }


@app.get("/knowledge/directions")
async def get_directions():
    """获取所有核查方向"""
    return {"directions": executor.knowledge_loader.load_directions()}


@app.get("/knowledge/risk-rules")
async def get_risk_rules():
    """获取风险规则"""
    return executor.knowledge_loader.load_risk_rules()


@app.post("/test/llm-directions")
async def test_llm_directions(base_facts: Dict[str, Any]):
    """测试 LLM 方向生成"""
    from scripts.llm_direction_planner import LLMDirectionPlanner
    planner = LLMDirectionPlanner()
    directions = planner.plan_directions_with_llm(base_facts)
    return {
        "directions": directions,
        "count": len(directions),
        "llm_count": len([d for d in directions if d.get("source") == "llm_generated"])
    }


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
