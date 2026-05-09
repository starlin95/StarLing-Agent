"""
任务分解器
将复杂的用户请求分解为可执行的子任务，支持递归分解和依赖关系构建
"""

import json
import logging
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime

from .intent_recognizer import Intent


@dataclass
class Task:
    """任务数据结构"""
    id: str  # 任务唯一标识
    name: str  # 任务名称
    description: str  # 任务描述
    type: str  # 任务类型：analysis, generation, planning, execution
    domain: str  # 领域：tech, marketing
    dependencies: List[str] = field(default_factory=list)  # 依赖的任务ID
    sub_tasks: List['Task'] = field(default_factory=list)  # 子任务
    parameters: Dict[str, Any] = field(default_factory=dict)  # 任务参数
    estimated_time: int = 0  # 预估执行时间（秒）
    priority: int = 1  # 优先级 1-5
    required_tools: List[str] = field(default_factory=list)  # 需要的工具
    output_format: str = "text"  # 输出格式
    executable: bool = False  # 是否可执行
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据

    def __post_init__(self):
        if not self.sub_tasks:
            self.sub_tasks = []


@dataclass
class TaskTree:
    """任务树数据结构"""
    root_task: Task
    all_tasks: Dict[str, Task] = field(default_factory=dict)
    _edges: Dict[str, List[str]] = field(default_factory=dict)

    def add_task(self, task: Task):
        self.all_tasks[task.id] = task
        if task.id not in self._edges:
            self._edges[task.id] = []
        for dep_id in task.dependencies:
            if dep_id in self.all_tasks:
                if dep_id not in self._edges:
                    self._edges[dep_id] = []
                self._edges[dep_id].append(task.id)

    def get_execution_order(self) -> List[str]:
        in_degree = {nid: 0 for nid in self.all_tasks}
        for src, targets in self._edges.items():
            for t in targets:
                if t in in_degree:
                    in_degree[t] += 1
        queue = [nid for nid, d in in_degree.items() if d == 0]
        order = []
        while queue:
            node = queue.pop(0)
            order.append(node)
            for t in self._edges.get(node, []):
                in_degree[t] -= 1
                if in_degree[t] == 0:
                    queue.append(t)
        return order if len(order) == len(self.all_tasks) else list(self.all_tasks.keys())


class TaskDecomposer:
    """
    任务分解器
    将复杂的意图分解为可执行的任务树
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化任务分解器

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 任务模板库
        self.task_templates = {
            'tech_advice': {
                'analysis': [
                    {
                        'name': '需求分析',
                        'type': 'analysis',
                        'description': '分析用户的技术需求和背景',
                        'required_tools': ['requirements_analyzer'],
                        'estimated_time': 60
                    },
                    {
                        'name': '技术调研',
                        'type': 'analysis',
                        'description': '调研相关技术和解决方案',
                        'required_tools': ['tech_researcher'],
                        'estimated_time': 120
                    }
                ],
                'planning': [
                    {
                        'name': '架构设计',
                        'type': 'planning',
                        'description': '设计系统架构和技术方案',
                        'required_tools': ['architect'],
                        'estimated_time': 180
                    },
                    {
                        'name': '实施计划',
                        'type': 'planning',
                        'description': '制定详细的实施步骤',
                        'required_tools': ['planner'],
                        'estimated_time': 90
                    }
                ],
                'generation': [
                    {
                        'name': '代码生成',
                        'type': 'generation',
                        'description': '生成示例代码和实现',
                        'required_tools': ['code_generator'],
                        'estimated_time': 150
                    }
                ]
            },
            'marketing_strategy': {
                'analysis': [
                    {
                        'name': '市场分析',
                        'type': 'analysis',
                        'description': '分析市场趋势和竞争对手',
                        'required_tools': ['market_analyzer'],
                        'estimated_time': 120
                    },
                    {
                        'name': '用户分析',
                        'type': 'analysis',
                        'description': '分析目标用户群体',
                        'required_tools': ['user_analyzer'],
                        'estimated_time': 90
                    }
                ],
                'planning': [
                    {
                        'name': '策略制定',
                        'type': 'planning',
                        'description': '制定营销策略和方案',
                        'required_tools': ['strategist'],
                        'estimated_time': 150
                    },
                    {
                        'name': '渠道规划',
                        'type': 'planning',
                        'description': '选择合适的营销渠道',
                        'required_tools': ['channel_planner'],
                        'estimated_time': 90
                    }
                ],
                'generation': [
                    {
                        'name': '内容生成',
                        'type': 'generation',
                        'description': '生成营销内容和素材',
                        'required_tools': ['content_generator'],
                        'estimated_time': 120
                    }
                ]
            },
            'analysis': {
                'analysis': [
                    {
                        'name': '数据收集',
                        'type': 'analysis',
                        'description': '收集相关数据和信息',
                        'required_tools': ['data_collector'],
                        'estimated_time': 90
                    },
                    {
                        'name': '数据分析',
                        'type': 'analysis',
                        'description': '对数据进行分析和解读',
                        'required_tools': ['data_analyzer'],
                        'estimated_time': 120
                    }
                ],
                'execution': [
                    {
                        'name': '报告生成',
                        'type': 'generation',
                        'description': '生成分析报告和建议',
                        'required_tools': ['report_generator'],
                        'estimated_time': 60
                    }
                ]
            },
            'generation': {
                'generation': [
                    {
                        'name': '内容创建',
                        'type': 'generation',
                        'description': '创建所需的内容',
                        'required_tools': ['content_creator'],
                        'estimated_time': 120
                    }
                ]
            }
        }

    async def decompose(self, intent: Intent, context: Dict[str, Any]) -> TaskTree:
        """
        分解意图为任务树

        Args:
            intent: 识别出的意图
            context: 上下文信息

        Returns:
            TaskTree: 任务树
        """
        self.logger.info(f"开始分解意图: {intent.type}")

        # 创建根任务
        root_task = Task(
            id=f"root_{datetime.now().timestamp()}",
            name=f"{intent.type}_task",
            description=f"处理{intent.type}类型的请求",
            type="root",
            domain=intent.domain,
            parameters=intent.entities,
            metadata={'intent': intent.type, 'confidence': intent.confidence}
        )

        # 创建任务树
        task_tree = TaskTree(root_task=root_task)
        task_tree.add_task(root_task)

        # 根据意图类型选择分解模板
        if intent.type in self.task_templates:
            templates = self.task_templates[intent.type]

            # 根据上下文和用户需求选择任务类型
            task_types = self._determine_task_types(intent, context)

            # 递归分解任务
            for task_type in task_types:
                if task_type in templates:
                    sub_tasks = await self._create_sub_tasks(
                        templates[task_type],
                        root_task.id,
                        intent,
                        context
                    )
                    for sub_task in sub_tasks:
                        task_tree.add_task(sub_task)

        # 建立任务间的依赖关系
        self._establish_dependencies(task_tree)

        # 优化任务树
        task_tree = self._optimize_task_tree(task_tree)

        self.logger.info(f"任务分解完成，共生成{len(task_tree.all_tasks)}个任务")

        return task_tree

    def _determine_task_types(self, intent: Intent, context: Dict[str, Any]) -> List[str]:
        """
        根据意图和上下文确定任务类型

        Args:
            intent: 意图对象
            context: 上下文信息

        Returns:
            List[str]: 任务类型列表
        """
        task_types = ['analysis']  # 默认都包含分析阶段

        # 根据意图类型添加更多任务类型
        if intent.type in ['tech_advice', 'marketing_strategy']:
            task_types.extend(['planning', 'generation'])
        elif intent.type == 'analysis':
            task_types.append('execution')
        elif intent.type == 'generation':
            task_types = ['generation']

        # 根据用户期望的输出调整
        params = getattr(intent, 'parameters', {}) or {}
        if 'quick_answer' in params.get('expectations', []):
            task_types = ['analysis']  # 只要分析，不要复杂的生成

        return task_types

    async def _create_sub_tasks(self, task_templates: List[Dict],
                              parent_id: str, intent: Intent,
                              context: Dict[str, Any]) -> List[Task]:
        """
        创建子任务

        Args:
            task_templates: 任务模板列表
            parent_id: 父任务ID
            intent: 意图对象
            context: 上下文信息

        Returns:
            List[Task]: 子任务列表
        """
        sub_tasks = []

        for template in task_templates:
            # 生成任务ID
            task_id = f"{parent_id}_{template['name']}_{datetime.now().timestamp()}"

            # 根据上下文调整任务参数
            parameters = template.get('parameters', {})
            parameters = self._adjust_parameters(parameters, intent, context)

            # 创建任务
            task = Task(
                id=task_id,
                name=template['name'],
                description=template['description'],
                type=template['type'],
                domain=intent.domain,
                parameters=parameters,
                estimated_time=self._adjust_time(template['estimated_time'], context),
                required_tools=template.get('required_tools', []),
                output_format=self._determine_output_format(template, intent),
                metadata={
                    'template_used': True,
                    'created_at': datetime.now().isoformat()
                }
            )

            # 如果任务需要进一步分解
            if not self._is_atomic_task(task, context):
                # 递归分解
                further_tasks = await self._further_decompose(task, intent, context)
                sub_tasks.extend(further_tasks)
            else:
                sub_tasks.append(task)

        return sub_tasks

    def _adjust_parameters(self, parameters: Dict[str, Any],
                          intent: Intent, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        根据上下文调整任务参数

        Args:
            parameters: 原始参数
            intent: 意图对象
            context: 上下文信息

        Returns:
            Dict[str, Any]: 调整后的参数
        """
        adjusted = parameters.copy()

        # 从意图实体中提取参数
        if intent.entities:
            adjusted.update(intent.entities)

        # 从上下文中提取参数
        if 'user_profile' in context:
            user_prefs = context['user_profile'].get('preferences', {})
            if 'depth' in user_prefs:
                adjusted['depth'] = user_prefs['depth']

        if 'history' in context:
            # 从历史对话中提取参数
            recent_queries = [h['query'] for h in context['history'][-5:]]
            adjusted['recent_queries'] = recent_queries

        return adjusted

    def _adjust_time(self, estimated_time: int, context: Dict[str, Any]) -> int:
        """
        根据上下文调整预估时间

        Args:
            estimated_time: 原始预估时间
            context: 上下文信息

        Returns:
            int: 调整后的时间
        """
        adjustment = 1.0

        # 根据项目规模调整
        if 'project_scale' in context:
            scale = context['project_scale']
            if scale == 'small':
                adjustment = 0.8
            elif scale == 'large':
                adjustment = 1.5

        # 根据紧急程度调整
        if 'urgency' in context:
            if context['urgency'] == 'high':
                adjustment *= 0.7

        return int(estimated_time * adjustment)

    def _determine_output_format(self, template: Dict, intent: Intent) -> str:
        """
        确定任务输出格式

        Args:
            template: 任务模板
            intent: 意图对象

        Returns:
            str: 输出格式
        """
        # 默认文本格式
        output_format = "text"

        # 根据意图类型决定
        if intent.type == 'tech_advice' and 'architect' in template.get('required_tools', []):
            output_format = "json"  # 架构设计通常需要JSON格式
        elif intent.type == 'marketing_strategy' and 'content_generator' in template.get('required_tools', []):
            output_format = "markdown"  # 营销策略使用markdown

        return output_format

    def _is_atomic_task(self, task: Task, context: Dict[str, Any]) -> bool:
        """
        判断任务是否是原子任务（不需要进一步分解）

        Args:
            task: 任务对象
            context: 上下文信息

        Returns:
            bool: 是否是原子任务
        """
        # 简单任务通常是原子任务
        if task.type in ['analysis', 'generation'] and len(task.required_tools) <= 1:
            return True

        # 根据任务复杂度判断
        complexity = task.parameters.get('complexity', 'medium')
        if complexity == 'simple':
            return True

        # 根据时间预估判断
        if task.estimated_time < 30:  # 小于30秒的任务认为是原子任务
            return True

        return False

    async def _further_decompose(self, task: Task, intent: Intent,
                               context: Dict[str, Any]) -> List[Task]:
        """
        进一步分解任务

        Args:
            task: 要分解的任务
            intent: 意图对象
            context: 上下文信息

        Returns:
            List[Task]: 分解后的子任务列表
        """
        sub_tasks = []

        # 根据任务类型进行分解
        if task.type == 'analysis':
            # 分析任务分解为数据收集和分析
            sub_tasks.append(Task(
                id=f"{task.id}_collect",
                name=f"{task.name}-数据收集",
                description=f"收集{task.name}所需的数据",
                type="analysis",
                domain=task.domain,
                parameters=task.parameters,
                estimated_time=int(task.estimated_time * 0.6),
                metadata={'parent': task.id}
            ))

            sub_tasks.append(Task(
                id=f"{task.id}_analyze",
                name=f"{task.name}-数据分析",
                description=f"分析{task.name}的数据",
                type="analysis",
                domain=task.domain,
                parameters=task.parameters,
                estimated_time=int(task.estimated_time * 0.4),
                dependencies=[f"{task.id}_collect"],
                metadata={'parent': task.id}
            ))

        elif task.type == 'planning':
            # 规划任务分解为方案设计和步骤制定
            sub_tasks.append(Task(
                id=f"{task.id}_design",
                name=f"{task.name}-方案设计",
                description=f"设计{task.name}的方案",
                type="planning",
                domain=task.domain,
                parameters=task.parameters,
                estimated_time=int(task.estimated_time * 0.7),
                metadata={'parent': task.id}
            ))

            sub_tasks.append(Task(
                id=f"{task.id}_steps",
                name=f"{task.name}-步骤制定",
                description=f"制定{task.name}的实施步骤",
                type="planning",
                domain=task.domain,
                parameters=task.parameters,
                estimated_time=int(task.estimated_time * 0.3),
                dependencies=[f"{task.id}_design"],
                metadata={'parent': task.id}
            ))

        return sub_tasks

    def _establish_dependencies(self, task_tree: TaskTree):
        """
        建立任务间的依赖关系

        Args:
            task_tree: 任务树
        """
        # 对于每个任务，检查其子任务的依赖关系
        for task_id, task in task_tree.all_tasks.items():
            if task.sub_tasks:
                # 子任务依赖父任务
                for sub_task in task.sub_tasks:
                    if sub_task.id not in task.dependencies:
                        task.dependencies.append(sub_task.id)

    def _optimize_task_tree(self, task_tree: TaskTree) -> TaskTree:
        """
        优化任务树

        Args:
            task_tree: 原始任务树

        Returns:
            TaskTree: 优化后的任务树
        """
        # 1. 移除重复任务
        task_tree = self._remove_duplicate_tasks(task_tree)

        # 2. 合并相似任务
        task_tree = self._merge_similar_tasks(task_tree)

        # 3. 优化任务顺序
        task_tree = self._optimize_task_order(task_tree)

        # 4. 更新预估时间
        self._update_estimated_times(task_tree)

        return task_tree

    def _remove_duplicate_tasks(self, task_tree: TaskTree) -> TaskTree:
        """
        移除重复的任务

        Args:
            task_tree: 任务树

        Returns:
            TaskTree: 去重后的任务树
        """
        unique_tasks = {}
        seen_names = {}

        for task_id, task in task_tree.all_tasks.items():
            # 检查是否有相同名称的任务
            if task.name in seen_names:
                # 如果有，则合并参数
                existing_id = seen_names[task.name]
                existing_task = task_tree.all_tasks[existing_id]

                # 合并参数
                existing_task.parameters.update(task.parameters)

                # 更新依赖关系
                for dep_id in task.dependencies:
                    if dep_id != existing_id:
                        if dep_id not in existing_task.dependencies:
                            existing_task.dependencies.append(dep_id)

                # 标记为需要删除
                task.metadata['_remove'] = True
            else:
                seen_names[task.name] = task_id
                unique_tasks[task_id] = task

        # 过滤掉标记为删除的任务
        task_tree.all_tasks = {k: v for k, v in unique_tasks.items()
                              if not v.metadata.get('_remove', False)}

        return task_tree

    def _merge_similar_tasks(self, task_tree: TaskTree) -> TaskTree:
        """
        合并相似的任务

        Args:
            task_tree: 任务树

        Returns:
            TaskTree: 合并后的任务树
        """
        # 这里可以实现相似任务的合并逻辑
        # 例如，两个连续的分析任务可以合并为一个

        return task_tree

    def _optimize_task_order(self, task_tree: TaskTree) -> TaskTree:
        """
        优化任务执行顺序

        Args:
            task_tree: 任务树

        Returns:
            TaskTree: 优化后的任务树
        """
        # 可以根据优先级和预估时间优化执行顺序
        # 例如，高优先级且耗时短的任务优先执行

        return task_tree

    def _update_estimated_times(self, task_tree: TaskTree):
        """
        更新任务的预估时间

        Args:
            task_tree: 任务树
        """
        # 从叶子节点开始，向上更新父任务的预估时间
        for task_id in task_tree.get_execution_order():
            task = task_tree.all_tasks[task_id]

            if task.sub_tasks:
                # 父任务的预估时间是所有子任务的总和
                total_time = sum(t.estimated_time for t in task.sub_tasks)
                task.estimated_time = int(total_time * 1.2)  # 增加20%的缓冲时间