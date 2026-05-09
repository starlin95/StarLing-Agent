"""
工具调用器
负责工具选择、参数准备和工具调用
"""

import asyncio
import importlib
from typing import Dict, List, Any, Optional, TYPE_CHECKING
from dataclasses import dataclass
from datetime import datetime
import logging

if TYPE_CHECKING:
    from interfaces.mcp.mcp_client import MCPClient


@dataclass
class Tool:
    """工具定义"""
    name: str  # 工具名称
    description: str  # 工具描述
    category: str  # 类别：analysis, generation, planning, execution
    input_schema: Dict[str, Any]  # 输入参数定义
    output_schema: Dict[str, Any]  # 输出结果定义
    async_function: Optional[callable] = None  # 异步函数
    sync_function: Optional[callable] = None  # 同步函数


@dataclass
class ToolResult:
    """工具执行结果"""
    tool_name: str  # 工具名称
    task_id: str  # 任务ID
    status: str  # 执行状态：success, failed, partial
    result: Any  # 执行结果
    execution_time: float  # 执行时间（秒）
    error: Optional[str] = None  # 错误信息
    confidence: float = 1.0  # 结果置信度


class ToolInvoker:
    """工具调用器"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 工具注册表
        self.tools: Dict[str, Tool] = {}

        # 加载内置工具
        self._load_builtin_tools()

        # 加载自定义工具
        self._load_custom_tools()

        # MCP配置
        self.mcp_config = config.get('tools', {}).get('mcp', {})
        self.mcp_enabled = self.mcp_config.get('enabled', False)

        # MCP客户端
        self.mcp_client = None
        if self.mcp_enabled:
            from interfaces.mcp.mcp_client import MCPClient
            self.mcp_client = MCPClient(self.mcp_config)

    def _load_builtin_tools(self):
        """加载内置工具"""
        # 分析类工具
        self.register_tool(Tool(
            name='requirements_analyzer',
            description='分析需求并提取关键信息',
            category='analysis',
            input_schema={'query': 'string'},
            output_schema={'requirements': 'list', 'priority': 'int'},
            sync_function=self._requirements_analyzer
        ))

        self.register_tool(Tool(
            name='tech_researcher',
            description='搜索和调研技术信息',
            category='analysis',
            input_schema={'topic': 'string', 'depth': 'int'},
            output_schema={'results': 'list', 'sources': 'list'},
            async_function=self._tech_researcher
        ))

        # 生成类工具
        self.register_tool(Tool(
            name='code_generator',
            description='生成代码片段和示例',
            category='generation',
            input_schema={'language': 'string', 'specification': 'string'},
            output_schema={'code': 'string', 'explanation': 'string'},
            sync_function=self._code_generator
        ))

        self.register_tool(Tool(
            name='content_generator',
            description='生成营销内容',
            category='generation',
            input_schema={'type': 'string', 'topic': 'string'},
            output_schema={'content': 'string', 'format': 'string'},
            sync_function=self._content_generator
        ))

    def _load_custom_tools(self):
        """加载自定义工具"""
        custom_tools = self.config.get('tools', {}).get('custom', [])
        for tool_config in custom_tools:
            try:
                # 动态加载工具模块
                module_path = tool_config['path']
                module = importlib.import_module(module_path)
                tool_class = getattr(module, tool_config['name'])

                # 注册工具
                tool = tool_class()
                self.register_tool(tool)
                self.logger.info(f"成功加载自定义工具: {tool_config['name']}")

            except Exception as e:
                self.logger.error(f"加载自定义工具失败 {tool_config['name']}: {str(e)}")

    def register_tool(self, tool: Tool):
        """注册工具"""
        self.tools[tool.name] = tool
        self.logger.debug(f"注册工具: {tool.name}")

    def select_tool(self, task: Any) -> Tool:
        """选择合适的工具"""
        # 根据任务类型和参数选择工具
        task_type = task.type

        # 简单匹配：根据任务类型选择
        if task_type == 'analysis':
            if 'requirements' in task.name.lower():
                return self.tools['requirements_analyzer']
            else:
                return self.tools['tech_researcher']
        elif task_type == 'generation':
            if 'code' in task.name.lower():
                return self.tools['code_generator']
            else:
                return self.tools['content_generator']

        # 默认返回第一个匹配的工具
        return self.tools.get(task.name, list(self.tools.values())[0])

    def prepare_params(self, tool: Tool, task: Any) -> Dict[str, Any]:
        """准备工具参数"""
        params = {}

        # 从任务参数中提取工具需要的参数
        for param_name in tool.input_schema.keys():
            if param_name in task.parameters:
                params[param_name] = task.parameters[param_name]
            else:
                # 设置默认值
                params[param_name] = None

        return params

    async def invoke_tool(self, tool: Tool, params: Dict[str, Any]) -> ToolResult:
        """调用工具"""
        start_time = datetime.now()

        try:
            # 优先使用MCP工具（如果启用）
            if self.mcp_enabled and tool.name.startswith('mcp_'):
                result = await self._invoke_mcp_tool(tool.name, params)
            elif self.mcp_client and self.mcp_enabled:
                # 使用MCP客户端调用内置工具
                result = await self.mcp_client.call_tool(tool.name, params)
            else:
                # 使用本地工具函数
                if tool.async_function:
                    result = await tool.async_function(**params)
                elif tool.sync_function:
                    result = tool.sync_function(**params)
                else:
                    raise ValueError(f"工具 {tool.name} 没有可执行函数")

            execution_time = (datetime.now() - start_time).total_seconds()

            return ToolResult(
                tool_name=tool.name,
                task_id=params.get('task_id', ''),
                status='success',
                result=result,
                execution_time=execution_time,
                confidence=1.0
            )

        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            self.logger.error(f"工具调用失败 {tool.name}: {str(e)}")

            return ToolResult(
                tool_name=tool.name,
                task_id=params.get('task_id', ''),
                status='failed',
                result=None,
                execution_time=execution_time,
                error=str(e),
                confidence=0.0
            )

    async def _invoke_mcp_tool(self, tool_name: str, params: Dict[str, Any]) -> Any:
        """调用MCP工具"""
        # 这里实现MCP工具调用逻辑
        self.logger.info(f"调用MCP工具: {tool_name}")
        # 模拟MCP调用
        return f"MCP工具 {tool_name} 的结果"

    async def initialize_mcp(self):
        """初始化MCP客户端"""
        if self.mcp_enabled and self.mcp_client:
            await self.mcp_client.initialize()

    async def _invoke_mcp_tool(self, tool_name: str, params: Dict[str, Any]) -> Any:
        """调用MCP工具"""
        if not self.mcp_client:
            raise ValueError("MCP客户端未初始化")

        # 去掉'mcp_'前缀
        actual_tool_name = tool_name[4:]
        return await self.mcp_client.call_tool(actual_tool_name, params)
    def _requirements_analyzer(self, query: str) -> Dict[str, Any]:
        """需求分析工具"""
        # 简单的关键词提取
        keywords = query.split()
        return {
            'requirements': keywords,
            'priority': 3,
            'complexity': 'medium'
        }

    async def _tech_researcher(self, topic: str, depth: int = 1) -> Dict[str, Any]:
        """技术研究工具"""
        # 模拟研究过程
        await asyncio.sleep(0.5)  # 模拟延迟

        return {
            'results': [f"{topic} 技术调研结果 1", f"{topic} 技术调研结果 2"],
            'sources': ['技术文档', '社区论坛', '官方文档']
        }

    def _code_generator(self, language: str, specification: str) -> Dict[str, Any]:
        """代码生成工具"""
        # 简化的代码生成（实际应使用LLM）
        code_examples = {
            'python': 'def example():\n    pass\n',
            'javascript': 'function example() {\n    // code here\n}',
            'java': 'public class Example {\n    // code here\n}'
        }

        return {
            'code': code_examples.get(language.lower(), '# code here'),
            'explanation': f'生成 {language} 代码，实现 {specification}'
        }

    def _content_generator(self, content_type: str, topic: str) -> Dict[str, Any]:
        """内容生成工具"""
        content_templates = {
            'social': f"# 社交媒体内容\n\n关于 {topic} 的精彩内容...",
            'blog': f"# 博客文章\n\n## {topic}\n\n这里是文章内容...",
            'ad': f"# 广告文案\n\n## {topic}\n\n引人注目的广告内容..."
        }

        return {
            'content': content_templates.get(content_type.lower(), '默认内容'),
            'format': 'markdown'
        }

    def discover_tools(self, query: str) -> List[Tool]:
        """发现工具"""
        # 简单的文本匹配
        matching_tools = []
        query_lower = query.lower()

        for tool in self.tools.values():
            if query_lower in tool.name.lower() or query_lower in tool.description.lower():
                matching_tools.append(tool)

        return matching_tools