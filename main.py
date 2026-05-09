"""
StarLing-Agent 主程序
整合所有组件，提供完整的AI agent服务和Web操作面板
"""

import asyncio
import logging
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from typing import Dict, Any, Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    query: str
    user_id: str = "anonymous"
    session_id: Optional[str] = None


class FeedbackRequest(BaseModel):
    session_id: str
    user_id: str
    query: str
    response: str
    rating: float
    category: str = "general"
    comment: str = ""


def create_app() -> FastAPI:
    app = FastAPI(
        title="StarLing-Agent API",
        description="基于17步流程的通用AI智能体系统 | Author: StarLin",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 延迟初始化组件
    agent = None
    evolution_engine = None

    def get_agent():
        nonlocal agent
        if agent is None:
            from core.agent.core_agent import UniversalAgent
            config = {
                'max_concurrent_tasks': 5,
                'timeout': 30,
                'tools': {'mcp': {'enabled': False}},
            }
            agent = UniversalAgent(config)
        return agent

    def get_evolution():
        nonlocal evolution_engine
        if evolution_engine is None:
            from core.evolution.evolution_engine import EvolutionEngine
            evolution_engine = EvolutionEngine({'evolution_interval': 3600})
        return evolution_engine

    # ========== 页面路由 ==========

    @app.get("/", response_class=HTMLResponse)
    async def dashboard():
        return DASHBOARD_HTML

    # ========== API 路由 ==========

    @app.get("/health")
    async def health_check():
        return {"status": "healthy", "service": "StarLing-Agent", "version": "1.0.0"}

    @app.post("/api/chat")
    async def chat(req: ChatRequest):
        a = get_agent()
        resp = await a.process_query(query=req.query, user_id=req.user_id, session_id=req.session_id)
        return {
            "response": resp.response,
            "confidence": resp.confidence,
            "steps": resp.steps,
            "processing_time": resp.processing_time,
            "session_id": resp.metadata.get("session_id"),
        }

    @app.get("/api/stats")
    async def get_stats():
        return get_agent().get_stats()

    @app.post("/api/feedback")
    async def add_feedback(req: FeedbackRequest):
        evo = get_evolution()
        await evo.add_feedback(
            session_id=req.session_id, user_id=req.user_id, query=req.query,
            response=req.response, rating=req.rating, category=req.category, comment=req.comment)
        return {"status": "ok"}

    @app.get("/api/evolution/dashboard")
    async def evolution_dashboard():
        return get_evolution().get_evolution_dashboard()

    @app.get("/api/evolution/history")
    async def evolution_history(limit: int = 10):
        return {"history": get_evolution().get_evolution_history(limit)}

    @app.get("/api/strategies/tech")
    async def tech_strategy(project_type: str = "web", scale: str = "medium"):
        from strategies.tech.tech_strategy_expert import TechStrategyExpert
        expert = TechStrategyExpert({})
        analysis = expert.analyze_requirements({
            'project_type': project_type, 'scale': scale,
            'features': [], 'integrations': [], 'performance': {},
            'security_level': 'basic'
        })
        return {
            "complexity": analysis.complexity,
            "estimated_effort": analysis.estimated_effort,
            "risks": analysis.risks,
            "recommendations": analysis.recommendations,
        }

    @app.get("/api/strategies/marketing")
    async def marketing_strategy(industry: str = "tech", region: str = "china"):
        from strategies.marketing.marketing_strategy_expert import MarketingStrategyExpert
        expert = MarketingStrategyExpert({})
        analysis = expert.analyze_market(industry, {'geographic': region})
        return {
            "market_size": analysis.market_size,
            "competitors": analysis.competitors,
            "trends": analysis.trends,
            "opportunities": analysis.opportunities,
            "recommendations": analysis.recommendations,
        }

    @app.post("/api/session/{session_id}/reset")
    async def reset_session(session_id: str):
        await get_agent().reset_session(session_id)
        return {"status": "ok"}

    @app.get("/api/session/{session_id}/history")
    async def session_history(session_id: str):
        history = await get_agent().get_session_history(session_id)
        return {"history": history}

    return app


# ========== Web Dashboard HTML ==========
DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>StarLing-Agent Dashboard</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0f172a;color:#e2e8f0;min-height:100vh}
.header{background:linear-gradient(135deg,#6366f1,#8b5cf6);padding:20px 32px;display:flex;align-items:center;justify-content:space-between}
.header h1{font-size:24px;font-weight:700}
.header .badge{background:rgba(255,255,255,.2);padding:4px 12px;border-radius:12px;font-size:12px}
.container{max-width:1200px;margin:0 auto;padding:24px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}
@media(max-width:768px){.grid{grid-template-columns:1fr}}
.card{background:#1e293b;border-radius:12px;padding:24px;border:1px solid #334155}
.card h2{font-size:16px;margin-bottom:16px;color:#a5b4fc;display:flex;align-items:center;gap:8px}
.stat-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.stat{text-align:center;padding:16px;background:#0f172a;border-radius:8px}
.stat .value{font-size:28px;font-weight:700;color:#818cf8}
.stat .label{font-size:12px;color:#94a3b8;margin-top:4px}
.chat-box{display:flex;flex-direction:column;height:400px}
.messages{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:12px}
.msg{padding:12px 16px;border-radius:12px;max-width:80%;font-size:14px;line-height:1.6;white-space:pre-wrap}
.msg.user{background:#4f46e5;align-self:flex-end}
.msg.agent{background:#334155;align-self:flex-start}
.msg.error{background:#7f1d1d;align-self:center;font-size:12px}
.input-row{display:flex;gap:8px;margin-top:12px}
input,textarea,select{background:#0f172a;border:1px solid #475569;color:#e2e8f0;border-radius:8px;padding:10px 14px;font-size:14px;outline:none;flex:1}
input:focus,textarea:focus{border-color:#818cf8}
button{background:#6366f1;color:white;border:none;border-radius:8px;padding:10px 20px;font-size:14px;cursor:pointer;transition:background .2s}
button:hover{background:#4f46e5}
button:disabled{opacity:.5;cursor:not-allowed}
.log{background:#0f172a;border-radius:8px;padding:12px;max-height:200px;overflow-y:auto;font-family:monospace;font-size:12px;color:#94a3b8}
.step{display:inline-block;background:#334155;padding:2px 8px;border-radius:4px;margin:2px;font-size:11px}
.tabs{display:flex;gap:4px;margin-bottom:16px}
.tab{padding:8px 16px;border-radius:8px 8px 0 0;background:#0f172a;cursor:pointer;font-size:13px;border:1px solid #334155;border-bottom:none}
.tab.active{background:#1e293b;color:#818cf8}
footer{text-align:center;padding:32px;color:#475569;font-size:12px}
</style>
</head>
<body>
<div class="header">
  <h1>StarLing-Agent</h1>
  <span class="badge">v1.0.0 | StarLin</span>
</div>
<div class="container">
  <!-- Stats -->
  <div class="grid" style="margin-bottom:20px">
    <div class="card">
      <h2>System Stats</h2>
      <div class="stat-grid">
        <div class="stat"><div class="value" id="s-total">0</div><div class="label">Interactions</div></div>
        <div class="stat"><div class="value" id="s-conf">0.0</div><div class="label">Avg Confidence</div></div>
        <div class="stat"><div class="value" id="s-time">0ms</div><div class="label">Avg Response</div></div>
      </div>
    </div>
    <div class="card">
      <h2>Quick Test</h2>
      <div style="display:flex;flex-direction:column;gap:8px">
        <button onclick="quickTest('tech')">Tech Strategy Analysis</button>
        <button onclick="quickTest('marketing')">Marketing Analysis</button>
        <button onclick="quickTest('chat')">Chat: What is AI?</button>
        <div id="quick-result" class="log" style="margin-top:8px;min-height:60px"></div>
      </div>
    </div>
  </div>
  <!-- Chat -->
  <div class="card" style="margin-bottom:20px">
    <h2>Chat</h2>
    <div class="chat-box">
      <div class="messages" id="messages">
        <div class="msg agent">Hello! I'm StarLing-Agent. How can I help you today?</div>
      </div>
      <div class="input-row">
        <input id="chat-input" placeholder="Type your message..." onkeydown="if(event.key==='Enter')sendChat()">
        <button id="send-btn" onclick="sendChat()">Send</button>
      </div>
    </div>
  </div>
  <!-- Bottom panels -->
  <div class="grid">
    <div class="card">
      <h2>Execution Steps</h2>
      <div id="steps-log" class="log">No steps yet. Send a message to see the 17-step process.</div>
    </div>
    <div class="card">
      <h2>System Log</h2>
      <div id="sys-log" class="log">System ready.</div>
    </div>
  </div>
</div>
<footer>StarLing-Agent v1.0.0 | Author: StarLin | MIT License</footer>

<script>
const API = '';
const $ = id => document.getElementById(id);

function log(msg) {
  const el = $('sys-log');
  el.innerHTML += `[${new Date().toLocaleTimeString()}] ${msg}\\n`;
  el.scrollTop = el.scrollHeight;
}

function addMsg(text, cls) {
  const el = $('messages');
  const div = document.createElement('div');
  div.className = 'msg ' + cls;
  div.textContent = text;
  el.appendChild(div);
  el.scrollTop = el.scrollHeight;
}

function showSteps(steps) {
  const el = $('steps-log');
  el.innerHTML = steps.map(s =>
    `[Step ${s.step}] ${s.action}` + (s.details ? ' | ' + JSON.stringify(s.details).slice(0,80) : '')
  ).join('\\n');
}

async function refreshStats() {
  try {
    const r = await fetch(API + '/api/stats');
    const d = await r.json();
    $('s-total').textContent = d.total_interactions || 0;
    $('s-conf').textContent = (d.average_confidence || 0).toFixed(2);
    $('s-time').textContent = ((d.average_processing_time || 0) * 1000).toFixed(0) + 'ms';
  } catch(e) {}
}

async function sendChat() {
  const input = $('chat-input');
  const text = input.value.trim();
  if (!text) return;
  input.value = '';
  addMsg(text, 'user');
  $('send-btn').disabled = true;
  log('Sending: ' + text);

  try {
    const r = await fetch(API + '/api/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({query: text, user_id: 'dashboard_user'})
    });
    const d = await r.json();
    addMsg(d.response || 'No response', 'agent');
    if (d.steps) showSteps(d.steps);
    log('Response received: ' + (d.confidence || 0).toFixed(2) + ' confidence');
    refreshStats();
  } catch(e) {
    addMsg('Error: ' + e.message, 'error');
    log('Error: ' + e.message);
  }
  $('send-btn').disabled = false;
}

async function quickTest(type) {
  const el = $('quick-result');
  el.textContent = 'Running...';
  try {
    let r;
    if (type === 'tech') {
      r = await fetch(API + '/api/strategies/tech');
    } else if (type === 'marketing') {
      r = await fetch(API + '/api/strategies/marketing');
    } else {
      r = await fetch(API + '/api/chat', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({query: 'What is artificial intelligence?', user_id: 'test'})
      });
    }
    const d = await r.json();
    el.textContent = JSON.stringify(d, null, 2).slice(0, 500);
    log('Quick test (' + type + ') completed');
    refreshStats();
  } catch(e) {
    el.textContent = 'Error: ' + e.message;
  }
}

refreshStats();
setInterval(refreshStats, 5000);
</script>
</body>
</html>"""


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    app = create_app()
    logger.info("StarLing-Agent starting...")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")


if __name__ == "__main__":
    main()
