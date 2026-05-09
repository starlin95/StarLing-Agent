"""
MCP (Model Context Protocol) 客户端
负责与MCP服务器通信，工具发现和管理
"""

import asyncio
import json
try:
    import aiohttp
except ImportError:
    aiohttp = None
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
import logging
try:
    import websockets
except ImportError:
    websockets = None
from urllib.parse import urljoin


@dataclass
class MCPTool:
    """MCP工具定义"""
    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    category: str = "general"
    version: str = "1.0"
    author: str = ""


@dataclass
class MCPResource:
    """MCP资源定义"""
    uri: str
    name: str
    description: str
    mime_type: str
    size: Optional[int] = None


@dataclass
class MCPError:
    """MCP错误"""
    code: int
    message: str
    data: Optional[Dict[str, Any]] = None


@dataclass
class MCPRequest:
    """MCP请求"""
    method: str
    params: Dict[str, Any]
    request_id: str
    timestamp: datetime


@dataclass
class MCPResponse:
    """MCP响应"""
    request_id: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[MCPError] = None
    timestamp: datetime = None


class MCPClient:
    """MCP客户端"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)

        # MCP服务器配置
        self.server_url = config.get('server_url', 'http://localhost:8080')
        self.ws_url = config.get('ws_url', 'ws://localhost:8080')
        self.api_key = config.get('api_key', '')

        # 会话管理
        self.session_id: Optional[str] = None
        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        self.http_session: Optional[aiohttp.ClientSession] = None

        # 工具和资源缓存
        self.tools: Dict[str, MCPTool] = {}
        self.resources: Dict[str, MCPResource] = {}

        # 回调函数
        self.tool_callbacks: Dict[str, Callable] = {}

    async def initialize(self):
        """初始化MCP客户端"""
        self.logger.info("初始化MCP客户端...")

        # 创建HTTP会话
        headers = {}
        if self.api_key:
            headers['Authorization'] = f'Bearer {self.api_key}'

        self.http_session = aiohttp.ClientSession(headers=headers)

        # 连接WebSocket
        if self.config.get('use_websocket', True):
            await self._connect_websocket()

        # �始化工具有效性检查
        await self._check_server_health()

        # 加载工具和资源
        await self._load_tools()
        await self._load_resources()

        self.logger.info("MCP客户端初始化完成")

    async def _connect_websocket(self):
        """连接WebSocket"""
        try:
            self.websocket = await websockets.connect(self.ws_url)
            self.logger.info(f"WebSocket连接成功: {self.ws_url}")

            # 启动消息监听
            asyncio.create_task(self._listen_messages())

        except Exception as e:
            self.logger.error(f"WebSocket连接失败: {str(e)}")
            raise

    async def _listen_messages(self):
        """监听WebSocket消息"""
        if not self.websocket:
            return

        try:
            async for message in self.websocket:
                data = json.loads(message)
                await self._handle_message(data)

        except websockets.exceptions.ConnectionClosed:
            self.logger.warning("WebSocket连接已关闭")
        except Exception as e:
            self.logger.error(f"监听消息时发生错误: {str(e)}")

    async def _handle_message(self, data: Dict[str, Any]):
        """处理接收到的消息"""
        message_type = data.get('type')

        if message_type == 'tool_result':
            # 处理工具执行结果
            tool_name = data.get('tool_name')
            result = data.get('result')
            callback = self.tool_callbacks.get(tool_name)

            if callback:
                await callback(result)

        elif message_type == 'notification':
            # 处理通知消息
            notification_type = data.get('notification_type')
            payload = data.get('payload')

            if notification_type == 'tools_updated':
                await self._load_tools()
            elif notification_type == 'resources_updated':
                await self._load_resources()

    async def _check_server_health(self):
        """检查服务器健康状态"""
        try:
            async with self.http_session.get(f"{self.server_url}/health") as response:
                if response.status == 200:
                    health_data = await response.json()
                    self.logger.info(f"MCP服务器健康状态: {health_data}")
                else:
                    raise Exception(f"服务器返回错误状态: {response.status}")
        except Exception as e:
            self.logger.error(f"检查服务器健康状态失败: {str(e)}")
            raise

    async def _load_tools(self):
        """加载可用工具"""
        try:
            async with self.http_session.get(f"{self.server_url}/tools") as response:
                if response.status == 200:
                    tools_data = await response.json()
                    self.tools = {}

                    for tool_data in tools_data:
                        tool = MCPTool(
                            name=tool_data['name'],
                            description=tool_data['description'],
                            input_schema=tool_data['input_schema'],
                            output_schema=tool_data['output_schema'],
                            category=tool_data.get('category', 'general'),
                            version=tool_data.get('version', '1.0'),
                            author=tool_data.get('author', '')
                        )
                        self.tools[tool.name] = tool

                    self.logger.info(f"加载了 {len(self.tools)} 个工具")
                else:
                    raise Exception(f"加载工具失败: {response.status}")
        except Exception as e:
            self.logger.error(f"加载工具失败: {str(e)}")

    async def _load_resources(self):
        """加载可用资源"""
        try:
            async with self.http_session.get(f"{self.server_url}/resources") as response:
                if response.status == 200:
                    resources_data = await response.json()
                    self.resources = {}

                    for resource_data in resources_data:
                        resource = MCPResource(
                            uri=resource_data['uri'],
                            name=resource_data['name'],
                            description=resource_data['description'],
                            mime_type=resource_data['mime_type'],
                            size=resource_data.get('size')
                        )
                        self.resources[resource.uri] = resource

                    self.logger.info(f"加载了 {len(self.resources)} 个资源")
        except Exception as e:
            self.logger.error(f"加载资源失败: {str(e)}")

    async def call_tool(self, tool_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """调用工具"""
        if tool_name not in self.tools:
            raise ValueError(f"工具 {tool_name} 不存在")

        tool = self.tools[tool_name]

        # 验证参数
        self._validate_params(tool.input_schema, params)

        # 准备请求
        request = MCPRequest(
            method="tool.call",
            params={
                "tool_name": tool_name,
                "parameters": params,
                "session_id": self.session_id
            },
            request_id=f"req_{datetime.now().timestamp()}",
            timestamp=datetime.now()
        )

        # 发送请求
        try:
            if self.websocket:
                # 使用WebSocket发送
                await self.websocket.send(json.dumps(asdict(request)))

                # 等待结果（通过回调或超时）
                result = await asyncio.wait_for(
                    self._wait_for_result(tool_name),
                    timeout=self.config.get('timeout', 30)
                )
                return result
            else:
                # 使用HTTP发送
                response = await self.http_session.post(
                    f"{self.server_url}/tool/{tool_name}",
                    json=params
                )

                if response.status == 200:
                    return await response.json()
                else:
                    error_data = await response.json()
                    raise Exception(f"工具调用失败: {error_data.get('message', '未知错误')}")

        except asyncio.TimeoutError:
            raise Exception(f"工具调用超时: {tool_name}")
        except Exception as e:
            self.logger.error(f"调用工具 {tool_name} 失败: {str(e)}")
            raise

    async def _wait_for_result(self, tool_name: str, timeout: int = 30) -> Dict[str, Any]:
        """等待工具执行结果"""
        future = asyncio.Future()

        def callback(result):
            if not future.done():
                future.set_result(result)

        self.tool_callbacks[tool_name] = callback

        try:
            return await asyncio.wait_for(future, timeout)
        finally:
            # 清理回调
            self.tool_callbacks.pop(tool_name, None)

    async def list_tools(self) -> List[MCPTool]:
        """列出所有可用工具"""
        return list(self.tools.values())

    async def get_tool(self, tool_name: str) -> Optional[MCPTool]:
        """获取特定工具"""
        return self.tools.get(tool_name)

    async def list_resources(self) -> List[MCPResource]:
        """列出所有可用资源"""
        return list(self.resources.values())

    async def get_resource(self, uri: str) -> Optional[MCPResource]:
        """获取特定资源"""
        return self.resources.get(uri)

    async def create_session(self, user_id: str = None) -> str:
        """创建会话"""
        request = MCPRequest(
            method="session.create",
            params={"user_id": user_id},
            request_id=f"sess_{datetime.now().timestamp()}",
            timestamp=datetime.now()
        )

        response = await self._send_http_request(request)
        self.session_id = response.get('session_id')
        return self.session_id

    async def close_session(self):
        """关闭会话"""
        if self.session_id:
            request = MCPRequest(
                method="session.close",
                params={"session_id": self.session_id},
                request_id=f"close_{datetime.now().timestamp()}",
                timestamp=datetime.now()
            )

            await self._send_http_request(request)
            self.session_id = None

    async def _send_http_request(self, request: MCPRequest) -> Dict[str, Any]:
        """发送HTTP请求"""
        async with self.http_session.post(
            f"{self.server_url}/rpc",
            json=asdict(request)
        ) as response:
            if response.status == 200:
                return await response.json()
            else:
                error_data = await response.json()
                raise Exception(f"RPC请求失败: {error_data.get('message', '未知错误')}")

    def _validate_params(self, schema: Dict[str, Any], params: Dict[str, Any]):
        """验证参数"""
        # 简化的参数验证（实际应该使用JSON Schema）
        required_params = schema.get('required', [])

        for param in required_params:
            if param not in params:
                raise ValueError(f"缺少必需参数: {param}")

    async def close(self):
        """关闭客户端"""
        if self.websocket:
            await self.websocket.close()
        if self.http_session:
            await self.http_session.close()

    async def __aenter__(self):
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()