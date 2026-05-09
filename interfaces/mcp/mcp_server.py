"""
MCP服务器适配器
将StarLing-Agent的工具适配为MCP工具
"""

import asyncio
import json
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
import logging
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
import uvicorn
import inspect

from .mcp_client import MCPTool, MCPResource


@dataclass
class MCPServerConfig:
    """MCP服务器配置"""
    host: str = "0.0.0.0"
    port: int = 8080
    api_key: str = ""
    enable_websocket: bool = True
    tool_timeout: int = 30


class MCPServer:
    """MCP服务器适配器"""

    def __init__(self, config: MCPServerConfig, tool_invoker):
        self.config = config
        self.tool_invoker = tool_invoker
        self.logger = logging.getLogger(__name__)

        # FastAPI应用
        self.app = FastAPI(title="StarLing-Agent MCP Server")
        self.setup_routes()

        # 活跃会话
        self.sessions: Dict[str, Dict[str, Any]] = {}

        # WebSocket连接
        self.websocket_connections: List[Any] = []

    def setup_routes(self):
        """设置API路由"""

        @self.app.get("/health")
        async def health_check():
            """健康检查"""
            return {"status": "ok", "timestamp": datetime.now().isoformat()}

        @self.app.get("/tools")
        async def list_tools():
            """列出所有可用工具"""
            tools = []

            for tool_name, tool in self.tool_invoker.tools.items():
                mcp_tool = MCPTool(
                    name=tool.name,
                    description=tool.description,
                    category=tool.category,
                    input_schema=tool.input_schema,
                    output_schema=tool.output_schema,
                    version="1.0",
                    author=""
                )
                tools.append(asdict(mcp_tool))

            return {"tools": tools}

        @self.app.get("/tool/{tool_name}")
        async def get_tool(tool_name: str):
            """获取特定工具"""
            if tool_name not in self.tool_invoker.tools:
                raise HTTPException(status_code=404, detail=f"Tool {tool_name} not found")

            tool = self.tool_invoker.tools[tool_name]
            return {
                "name": tool.name,
                "description": tool.description,
                "category": tool.category,
                "input_schema": tool.input_schema,
                "output_schema": tool.output_schema,
                "version": "1.0",
                "author": ""
            }

        @self.app.post("/tool/{tool_name}")
        async def call_tool(tool_name: str, params: Dict[str, Any], background_tasks: BackgroundTasks):
            """调用工具"""
            if tool_name not in self.tool_invoker.tools:
                raise HTTPException(status_code=404, detail=f"Tool {tool_name} not found")

            # 创建模拟任务
            @dataclass
            class MockTask:
                id: str
                type: str
                name: str
                parameters: Dict[str, Any]
                requires_tool: bool = True

                async def execute(self):
                    pass

            task = MockTask(
                id=f"task_{datetime.now().timestamp()}",
                type=self.tool_invoker.tools[tool_name].category,
                name=tool_name,
                parameters=params
            )

            try:
                # 使用ToolInvoker调用工具
                result = await self.tool_invoker.invoke_tool(
                    self.tool_invoker.tools[tool_name],
                    params
                )

                # 通知WebSocket客户端
                background_tasks.add_task(
                    self._notify_websocket_clients,
                    {
                        "type": "tool_result",
                        "tool_name": tool_name,
                        "result": asdict(result)
                    }
                )

                return {
                    "status": "success",
                    "result": asdict(result)
                }

            except Exception as e:
                raise HTTPException(
                    status_code=500,
                    detail=f"Tool execution failed: {str(e)}"
                )

        @self.app.get("/resources")
        async def list_resources():
            """列出所有可用资源"""
            # 目前返回空列表，可以扩展
            return {"resources": []}

        @self.app.post("/session")
        async def create_session(user_id: str = None):
            """创建会话"""
            session_id = f"session_{datetime.now().timestamp()}"

            self.sessions[session_id] = {
                "user_id": user_id,
                "created_at": datetime.now().isoformat(),
                "last_activity": datetime.now().isoformat()
            }

            return {"session_id": session_id}

        @self.app.delete("/session/{session_id}")
        async def close_session(session_id: str):
            """关闭会话"""
            if session_id in self.sessions:
                del self.sessions[session_id]
                return {"status": "ok"}
            else:
                raise HTTPException(status_code=404, detail="Session not found")

        @self.app.post("/rpc")
        async def rpc_call(request: Dict[str, Any]):
            """RPC调用"""
            method = request.get("method")
            params = request.get("params", {})
            request_id = request.get("request_id")

            if method == "session.create":
                session_id = await self.create_session(params.get("user_id"))
                return {
                    "request_id": request_id,
                    "result": {"session_id": session_id}
                }
            elif method == "session.close":
                await self.close_session(params.get("session_id"))
                return {
                    "request_id": request_id,
                    "result": {"status": "ok"}
                }
            else:
                raise HTTPException(status_code=400, detail="Unknown method")

    async def _notify_websocket_clients(self, message: Dict[str, Any]):
        """通知WebSocket客户端"""
        # 这里简化实现，实际应该使用WebSocket广播
        pass

    async def start(self):
        """启动服务器"""
        config = uvicorn.Config(
            self.app,
            host=self.config.host,
            port=self.config.port,
            log_level="info"
        )
        server = uvicorn.Server(config)

        self.logger.info(f"MCP服务器启动在 {self.config.host}:{self.config.port}")
        await server.serve()

    async def add_websocket_handler(self, handler):
        """添加WebSocket处理器"""
        self.websocket_connections.append(handler)


class MCPServerAdapter:
    """MCP服务器适配器"""

    def __init__(self, config: MCPServerConfig, tool_invoker):
        self.config = config
        self.tool_invoker = tool_invoker
        self.server = MCPServer(config, tool_invoker)
        self.logger = logging.getLogger(__name__)

    def register_builtin_tools(self):
        """注册内置工具"""
        # 注册所有工具到MCP服务器
        for tool_name, tool in self.tool_invoker.tools.items():
            # 工具已经由ToolInvoker管理，无需重复注册
            pass

    async def start_server(self):
        """启动服务器"""
        await self.server.start()

    def get_server_url(self) -> str:
        """获取服务器URL"""
        return f"http://{self.config.host}:{self.config.port}"

    def get_ws_url(self) -> str:
        """获取WebSocket URL"""
        return f"ws://{self.config.host}:{self.config.port}"