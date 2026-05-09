"""
策略生成器
根据任务树生成详细的执行计划，是17步流程中的第5步：生成执行计划
"""

import json
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .task_decomposer import TaskTree, Task


@dataclass
class ExecutionStep:
    """执行步骤"""
    id: str  # 步骤ID
    name: str  # 步骤名称
    description: str  # 步骤描述
    task_id: str  # 关联的任务ID
    action: str  # 执行动作类型：analyze, generate, plan, execute
    parameters: Dict[str, Any] = field(default_factory=dict)  # 执行参数
    estimated_time: int = 60  # 预估时间（秒）
    required_resources: List[str] = field(default_factory=list)  # 需要的资源
    dependencies: List[str] = field(default_factory=list)  # 依赖的步骤ID
    output: str = ""  # 期望的输出格式
    success_criteria: str = ""  # 成功标准
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class ExecutionPlan:
    """执行计划"""
    id: str  # 计划ID
    name: str  # 计划名称
    type: str  # 计划类型：tech_advice, marketing_strategy, analysis, etc.
    description: str  # 计划描述
    domain: str  # 领域：tech, marketing, cross_domain
    steps: List[ExecutionStep] = field(default_factory=list)  # 执行步骤
    estimated_duration: int = 0  # 预估总时长（秒）
    resource_requirements: Dict[str, Any] = field(default_factory=dict)  # 资源需求
    risks: List[Dict[str, Any]] = field(default_factory=list)  # 风险评估
    success_metrics: List[str] = field(default_factory=list)  # 成功指标
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


class StrategyGenerator:
    """
    策略生成器
    根据任务树生成详细的执行计划
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化策略生成器

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 策略模板库
        self.strategy_templates = {
            'tech_advice': {
                'name': '技术咨询策略',
                'actions': [
                    'requirements_analysis',
                    'tech_research',
                    'architecture_design',
                    'implementation_planning',
                    'code_generation'
                ],
                'risk_factors': [
                    '技术复杂性',
                    '依赖外部服务',
                    '时间估算偏差'
                ]
            },
            'marketing_strategy': {
                'name': '营销策略',
                'actions': [
                    'market_analysis',
                    'user_research',
                    'strategy_formulation',
                    'channel_planning',
                    'content_creation'
                ],
                'risk_factors': [
                    '市场变化',
                    '用户行为变化',
                    '资源限制'
                ]
            },
            'analysis': {
                'name': '分析策略',
                'actions': [
                    'data_collection',
                    'data_processing',
                    'pattern_recognition',
                    'insight_generation'
                ],
                'risk_factors': [
                    '数据质量',
                    '分析偏差',
                    '时间限制'
                ]
            },
            'generation': {
                'name': '生成策略',
                'actions': [
                    'requirement_understanding',
                    'content_planning',
                    'content_creation',
                    'quality_review'
                ],
                'risk_factors': [
                    '理解偏差',
                    '质量问题',
                    '合规风险'
                ]
            }
        }

        # 资源映射
        self.resource_mapping = {
            'tech': {
                'experts': ['system_architect', 'tech_lead', 'developer'],
                'tools': ['code_analyzer', 'architecture_diagrammer', 'api_client'],
                'services': ['github', 'stackoverflow', 'documentation']
            },
            'marketing': {
                'experts': ['marketer', 'content_strategist', 'data_analyst'],
                'tools': ['social_media_analyzer', 'seo_checker', 'content_generator'],
                'services': ['google_analytics', 'social_media_apis', 'keyword_researcher']
            }
        }

    async def generate(self, task_tree: TaskTree,
                     context: Dict[str, Any]) -> ExecutionPlan:
        """
        生成执行计划

        Args:
            task_tree: 任务树
            context: 上下文信息

        Returns:
            ExecutionPlan: 执行计划
        """
        self.logger.info("开始生成执行计划")

        # 创建执行计划
        plan_id = f"plan_{datetime.now().timestamp()}"
        root_task = task_tree.root_task

        plan_type = root_task.metadata.get('intent', 'unknown')
        plan_name = f"{self.strategy_templates.get(plan_type, {}).get('name', '执行计划')}"

        plan = ExecutionPlan(
            id=plan_id,
            name=plan_name,
            type=plan_type,
            description=f"为{root_task.name}生成的执行计划",
            domain=root_task.domain,
            metadata={
                'task_tree_id': root_task.id,
                'created_at': datetime.now().isoformat()
            }
        )

        # 根据任务树生成执行步骤
        plan.steps = self._generate_steps(task_tree, context)

        # 计算总预估时间
        plan.estimated_duration = sum(step.estimated_time for step in plan.steps)

        # 确定资源需求
        plan.resource_requirements = self._determine_resource_requirements(
            plan,
            task_tree
        )

        # 评估风险
        plan.risks = self._assess_risks(plan, task_tree)

        # 定义成功指标
        plan.success_metrics = self._define_success_metrics(plan, task_tree)

        self.logger.info(f"执行计划生成完成，共{len(plan.steps)}个步骤，预估时长{plan.estimated_duration}秒")

        return plan

    def _generate_steps(self, task_tree: TaskTree,
                       context: Dict[str, Any]) -> List[ExecutionStep]:
        """
        根据任务树生成执行步骤

        Args:
            task_tree: 任务树
            context: 上下文信息

        Returns:
            List[ExecutionStep]: 执行步骤列表
        """
        steps = []

        # 获取任务的执行顺序
        execution_order = task_tree.get_execution_order()

        # 为每个任务创建对应的执行步骤
        for task_id in execution_order:
            task = task_tree.all_tasks[task_id]

            # 跳过根任务
            if task.id == task_tree.root_task.id:
                continue

            # 创建执行步骤
            step = ExecutionStep(
                id=f"step_{len(steps) + 1}",
                name=task.name,
                description=task.description,
                task_id=task.id,
                action=task.type,
                parameters=task.parameters,
                estimated_time=task.estimated_time,
                required_resources=task.required_tools.copy(),
                dependencies=task.dependencies,
                output=task.output_format,
                success_criteria=self._determine_success_criteria(task),
                metadata={
                    'task_type': task.type,
                    'domain': task.domain
                }
            )

            # 根据任务类型调整步骤内容
            step = self._enhance_step(step, context)

            steps.append(step)

        # 优化步骤顺序
        steps = self._optimize_steps(steps)

        return steps

    def _enhance_step(self, step: ExecutionStep,
                      context: Dict[str, Any]) -> ExecutionStep:
        """
        增强执行步骤的内容

        Args:
            step: 执行步骤
            context: 上下文信息

        Returns:
            ExecutionStep: 增强后的执行步骤
        """
        # 根据步骤类型添加详细信息
        if step.action == 'analysis':
            step.description += " - 深度分析以获取关键洞察"
            step.required_resources.extend(['analyzer', 'data_processor'])

        elif step.action == 'planning':
            step.description += " - 制定详细的实施计划"
            step.required_resources.extend(['planner', 'validator'])

        elif step.action == 'generation':
            step.description += " - 生成高质量的内容"
            step.required_resources.extend(['generator', 'quality_checker'])

        # 根据上下文添加必要的资源
        if 'urgency' in context and context['urgency'] == 'high':
            step.required_resources.append('fast_executor')
            step.estimated_time = int(step.estimated_time * 0.8)

        if 'budget' in context:
            step.parameters['budget'] = context['budget']

        return step

    def _determine_success_criteria(self, task: Task) -> str:
        """
        确定任务的成功标准

        Args:
            task: 任务对象

        Returns:
            str: 成功标准描述
        """
        criteria_map = {
            'analysis': "完成深度分析，提供3个以上关键洞察",
            'planning': "提供完整的实施计划，包含时间节点和资源分配",
            'generation': "生成符合要求的内容，质量评分>=4.5/5",
            'execution': "成功执行，结果符合预期",
            'root': "整体方案满足用户需求"
        }

        base_criteria = criteria_map.get(task.type, "成功完成任务")

        # 根据任务参数添加具体要求
        if 'quality_level' in task.parameters:
            quality = task.parameters['quality_level']
            base_criteria = f"{base_criteria}，质量等级：{quality}"

        if 'deadline' in task.parameters:
            base_criteria = f"{base_criteria}，在截止时间前完成"

        return base_criteria

    def _optimize_steps(self, steps: List[ExecutionStep]) -> List[ExecutionStep]:
        """
        优化执行步骤

        Args:
            steps: 原始步骤列表

        Returns:
            List[ExecutionStep]: 优化后的步骤列表
        """
        # 合并可以并行执行的步骤
        parallel_groups = self._find_parallel_steps(steps)

        if parallel_groups:
            # 如果有可以并行的步骤，创建并行执行组
            optimized_steps = []
            for group in parallel_groups:
                if len(group) == 1:
                    optimized_steps.append(group[0])
                else:
                    # 创建并行组步骤
                    group_step = ExecutionStep(
                        id=f"parallel_group_{len(optimized_steps)}",
                        name="并行执行",
                        description=f"并行执行{len(group)}个步骤以提升效率",
                        task_id="group",
                        action="parallel",
                        estimated_time=max(s.estimated_time for s in group),
                        required_resources=[],
                        dependencies=group[0].dependencies,
                        output="json",
                        metadata={
                            'parallel_tasks': [s.id for s in group],
                            'sub_steps': group
                        }
                    )
                    optimized_steps.append(group_step)
            steps = optimized_steps

        # 调整步骤顺序以优化执行
        steps = self._reorder_steps(steps)

        return steps

    def _find_parallel_steps(self, steps: List[ExecutionStep]) -> List[List[ExecutionStep]]:
        """
        找出可以并行执行的步骤

        Args:
            steps: 步骤列表

        Returns:
            List[List[ExecutionStep]]: 可以并行的步骤组
        """
        groups = []
        current_group = []
        current_deps = set()

        for step in steps:
            # 检查步骤是否可以加入当前组
            can_parallel = True
            for dep in step.dependencies:
                if dep in [s.id for s in current_group] or dep not in current_deps:
                    can_parallel = False
                    break

            if can_parallel and current_group:
                current_group.append(step)
            else:
                # 开始新的组
                if current_group:
                    groups.append(current_group)
                current_group = [step]
                current_deps = set([step.id] + step.dependencies)

        if current_group:
            groups.append(current_group)

        return groups

    def _reorder_steps(self, steps: List[ExecutionStep]) -> List[ExecutionStep]:
        """
        重新排序步骤以优化执行

        Args:
            steps: 原始步骤列表

        Returns:
            List[ExecutionStep]: 排序后的步骤列表
        """
        # 将耗时短的步骤排在前面（在依赖关系允许的情况下）
        sorted_steps = sorted(
            steps,
            key=lambda x: (len(x.dependencies), x.estimated_time)
        )

        return sorted_steps

    def _determine_resource_requirements(self, plan: ExecutionPlan,
                                       task_tree: TaskTree) -> Dict[str, Any]:
        """
        确定资源需求

        Args:
            plan: 执行计划
            task_tree: 任务树

        Returns:
            Dict[str, Any]: 资源需求
        """
        requirements = {
            'experts': set(),
            'tools': set(),
            'services': set(),
            'compute': 'standard',  # standard, high, ultra
            'storage': 'minimal'  # minimal, standard, high
        }

        # 收集所有步骤的资源需求
        for step in plan.steps:
            # 专家资源
            if 'experts' in step.metadata:
                requirements['experts'].update(step.metadata['experts'])

            # 工具资源
            requirements['tools'].update(step.required_resources)

            # 服务资源
            if 'services' in step.metadata:
                requirements['services'].update(step.metadata['services'])

        # 根据计划类型和复杂度调整资源
        if plan.type == 'tech_advice':
            requirements['experts'].update(['system_architect', 'tech_lead'])
            requirements['compute'] = 'high'
            requirements['storage'] = 'standard'

        elif plan.type == 'marketing_strategy':
            requirements['experts'].update(['marketer', 'content_strategist'])
            requirements['compute'] = 'standard'
            requirements['storage'] = 'high'

        # 转换集合为列表
        requirements['experts'] = list(requirements['experts'])
        requirements['tools'] = list(requirements['tools'])
        requirements['services'] = list(requirements['services'])

        return requirements

    def _assess_risks(self, plan: ExecutionPlan,
                      task_tree: TaskTree) -> List[Dict[str, Any]]:
        """
        评估风险

        Args:
            plan: 执行计划
            task_tree: 任务树

        Returns:
            List[Dict[str, Any]]: 风险列表
        """
        risks = []

        # 从策略模板中获取基础风险因素
        template = self.strategy_templates.get(plan.type, {})
        base_risks = template.get('risk_factors', [])

        for risk_factor in base_risks:
            risks.append({
                'factor': risk_factor,
                'level': 'medium',
                'impact': 'medium',
                'mitigation': self._get_risk_mitigation(risk_factor)
            })

        # 根据计划时长评估时间风险
        if plan.estimated_duration > 600:  # 超过10分钟
            risks.append({
                'factor': '时间风险',
                'level': 'high',
                'impact': 'medium',
                'mitigation': '提供进度更新，支持部分结果返回'
            })

        # 根据步骤复杂度评估复杂度风险
        complex_steps = [s for s in plan.steps if len(s.parameters) > 5]
        if len(complex_steps) > len(plan.steps) / 2:
            risks.append({
                'factor': '复杂度风险',
                'level': 'high',
                'impact': 'high',
                'mitigation': '采用迭代式方法，分步验证'
            })

        # 根据依赖关系评估依赖风险
        max_deps = max(len(s.dependencies) for s in plan.steps) if plan.steps else 0
        if max_deps > 3:
            risks.append({
                'factor': '依赖风险',
                'level': 'medium',
                'impact': 'high',
                'mitigation': '设置依赖超时，提供降级方案'
            })

        return risks

    def _get_risk_mitigation(self, risk_factor: str) -> str:
        """
        获取风险缓解措施

        Args:
            risk_factor: 风险因素

        Returns:
            str: 缓解措施
        """
        mitigation_map = {
            '技术复杂性': '分解任务，使用已知的技术方案',
            '依赖外部服务': '设置超时和重试机制，准备备选方案',
            '时间估算偏差': '提供实时进度，支持部分结果返回',
            '市场变化': '定期更新数据，使用最新市场信息',
            '用户行为变化': '保持数据分析，及时调整策略',
            '资源限制': '优化资源使用，按优先级分配',
            '数据质量': '数据验证，使用多个数据源',
            '分析偏差': '采用多种分析方法，交叉验证',
            '时间限制': '优先级排序，确保核心任务完成',
            '理解偏差': '确认理解，提供中间结果',
            '质量问题': '多轮质量检查，优化流程',
            '合规风险': '遵守相关法规，内容审查'
        }

        return mitigation_map.get(risk_factor, '持续监控，及时调整')

    def _define_success_metrics(self, plan: ExecutionPlan,
                               task_tree: TaskTree) -> List[str]:
        """
        定义成功指标

        Args:
            plan: 执行计划
            task_tree: 任务树

        Returns:
            List[str]: 成功指标列表
        """
        metrics = []

        # 基础指标
        metrics.append('用户满意度 >= 4.5/5')
        metrics.append('所有步骤成功完成')
        metrics.append('执行时间在预估时间的80%-120%范围内')

        # 根据计划类型添加特定指标
        if plan.type == 'tech_advice':
            metrics.append('技术方案可行性验证通过')
            metrics.append('代码示例可直接运行')
            metrics.append('架构设计符合最佳实践')

        elif plan.type == 'marketing_strategy':
            metrics.append('营销策略符合市场需求')
            metrics.append('内容质量评分 >= 4.0/5')
            metrics.append('ROI预测合理可信')

        elif plan.type == 'analysis':
            metrics.append('分析结果准确率 >= 85%')
            metrics.append('提供至少3个关键洞察')
            metrics.append('数据来源可靠可追溯')

        elif plan.type == 'generation':
            metrics.append('生成内容符合要求')
            metrics.append('内容质量评分 >= 4.0/5')
            metrics.append('无版权和合规问题')

        return metrics