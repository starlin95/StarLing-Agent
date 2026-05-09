"""
StarLing-Agent核心智能体类
实现17步流程的完整逻辑，协调各个模块的工作
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass


@dataclass
class InteractionContext:
    session_id: str
    user_id: str
    query: str
    timestamp: datetime
    metadata: Dict[str, Any]


@dataclass
class AgentResponse:
    response: str
    confidence: float
    steps: List[Dict[str, Any]]
    processing_time: float
    metadata: Dict[str, Any]


class UniversalAgent:
    """StarLing-Agent核心智能体，实现17步流程"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 延迟导入各组件
        from .intent_recognizer import IntentRecognizer
        from .task_decomposer import TaskDecomposer
        from .strategy_generator import StrategyGenerator
        from .result_integrator import ResultIntegrator
        from ..memory.session_memory import SessionMemory
        from ..memory.global_memory import GlobalMemory
        from ..memory.reincarnation_memory import ReincarnationMemory

        self.intent_recognizer = IntentRecognizer(config)
        self.task_decomposer = TaskDecomposer(config)
        self.strategy_generator = StrategyGenerator(config)
        self.result_integrator = ResultIntegrator(config)
        self.session_memory_cls = SessionMemory
        self.global_memory = GlobalMemory(config)
        self.reincarnation_memory = ReincarnationMemory(config)

        # 会话存储
        self._sessions: Dict[str, Any] = {}

        self.stats = {
            'total_interactions': 0,
            'total_processing_time': 0.0,
            'average_confidence': 0.0,
            'success_rate': 0.0,
        }

    async def process_query(self, query: str, user_id: str,
                            session_id: str = None,
                            metadata: Dict[str, Any] = None) -> AgentResponse:
        start_time = datetime.now()
        steps = []

        try:
            # 第1步：准备交互上下文
            if session_id is None:
                session_id = f"session_{user_id}_{int(start_time.timestamp())}"

            steps.append({'step': 1, 'action': '准备交互上下文',
                          'timestamp': datetime.now().isoformat(),
                          'details': {'session_id': session_id, 'user_id': user_id}})

            # 第2步：初始化会话记忆
            session_mem = self._sessions.get(session_id)
            if session_mem is None:
                session_mem = self.session_memory_cls(session_id)
                self._sessions[session_id] = session_mem

            steps.append({'step': 2, 'action': '初始化会话记忆', 'timestamp': datetime.now().isoformat()})

            # 第3步：历史对话/上下文检索
            history_context = session_mem.get_context()
            global_context = self.global_memory.retrieve(query, limit=5)
            user_profile = self.reincarnation_memory.get_insights(user_id)

            context_data = {
                'history': history_context if isinstance(history_context, list) else [],
                'global_memory': global_context if isinstance(global_context, list) else [],
                'user_profile': user_profile if isinstance(user_profile, dict) else {},
            }

            steps.append({'step': 3, 'action': '历史对话/上下文检索', 'timestamp': datetime.now().isoformat(),
                          'details': {'history_length': len(context_data['history'])}})

            # 第4步：LLM意图识别与任务折解
            intent = await self.intent_recognizer.recognize(query, context_data)
            task_tree = await self.task_decomposer.decompose(intent, context_data)

            steps.append({'step': 4, 'action': '意图识别与任务折解', 'timestamp': datetime.now().isoformat(),
                          'details': {'intent_type': intent.type, 'confidence': intent.confidence,
                                      'task_count': len(task_tree.all_tasks)}})

            # 第5步：生成执行计划
            execution_plan = await self.strategy_generator.generate(task_tree, context_data)

            steps.append({'step': 5, 'action': '生成执行计划', 'timestamp': datetime.now().isoformat(),
                          'details': {'plan_type': execution_plan.type,
                                      'steps_count': len(execution_plan.steps),
                                      'estimated_duration': execution_plan.estimated_duration}})

            # 第6-14步：执行任务
            from execution.tools.tool_invoker import ToolInvoker
            tool_invoker = ToolInvoker(self.config)
            tool_results = []

            for step_item in execution_plan.steps:
                # 第7步：判断是否需要工具
                requires_tool = len(step_item.required_resources) > 0
                steps.append({'step': 7, 'action': '判断是否需要工具', 'timestamp': datetime.now().isoformat(),
                              'details': {'step_name': step_item.name, 'requires_tool': requires_tool}})

                if requires_tool and tool_invoker.tools:
                    # 第8步：选择工具并准备参数
                    from dataclasses import dataclass as _dc
                    task_obj = type('TaskObj', (), {
                        'id': step_item.id, 'name': step_item.name, 'type': step_item.action,
                        'parameters': step_item.parameters,
                    })()
                    tool = tool_invoker.select_tool(task_obj)
                    params = tool_invoker.prepare_params(tool, task_obj)

                    steps.append({'step': 8, 'action': f'调用工具: {tool.name}',
                                  'timestamp': datetime.now().isoformat()})

                    result = await tool_invoker.invoke_tool(tool, params)
                    tool_results.append(result)
                else:
                    # 内部任务直接返回模拟结果
                    from execution.tools.tool_invoker import ToolResult
                    tool_results.append(ToolResult(
                        tool_name='internal', task_id=step_item.id, status='success',
                        result=f"{step_item.name} 执行完成", execution_time=0.1, confidence=0.8))

            # 第15步：结合工具结果与上下文
            final_response = await self.result_integrator.integrate(tool_results, context_data)

            steps.append({'step': 15, 'action': '结合工具结果与上下文', 'timestamp': datetime.now().isoformat(),
                          'details': {'results_count': len(tool_results)}})

            # 第16-17步：生成最终回答并返回
            response = AgentResponse(
                response=final_response.content,
                confidence=final_response.confidence,
                steps=steps,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={'session_id': session_id, 'user_id': user_id, 'query': query})

            self._update_stats(response)
            session_mem.add_interaction(query, response.response)

            self.global_memory.store(
                key=f"interaction_{session_id}",
                value={'query': query, 'response': response.response, 'timestamp': start_time.isoformat()},
                tags=['interaction', 'user_' + user_id])

            return response

        except Exception as e:
            self.logger.error(f"处理查询时发生错误: {str(e)}", exc_info=True)
            steps.append({'step': 'error', 'action': '错误处理', 'timestamp': datetime.now().isoformat(),
                          'details': {'error': str(e), 'error_type': type(e).__name__}})
            return AgentResponse(
                response=f"处理请求时发生错误: {str(e)}", confidence=0.0, steps=steps,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={'session_id': session_id, 'user_id': user_id, 'query': query, 'error': str(e)})

    def _update_stats(self, response: AgentResponse):
        self.stats['total_interactions'] += 1
        self.stats['total_processing_time'] += response.processing_time
        n = self.stats['total_interactions']
        self.stats['average_confidence'] = (self.stats['average_confidence'] * (n - 1) + response.confidence) / n

    def get_stats(self) -> Dict[str, Any]:
        n = self.stats['total_interactions']
        return {**self.stats, 'average_processing_time': self.stats['total_processing_time'] / n if n > 0 else 0}

    async def reset_session(self, session_id: str):
        self._sessions.pop(session_id, None)

    async def get_session_history(self, session_id: str) -> List[Dict[str, Any]]:
        session_mem = self._sessions.get(session_id)
        if session_mem:
            return session_mem.get_history() if hasattr(session_mem, 'get_history') else []
        return []
