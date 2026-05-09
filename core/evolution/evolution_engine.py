"""
进化引擎
协调反馈学习、性能优化和知识更新，实现完整的自我进化能力
"""

import asyncio
import json
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
import logging

from .feedback_learner import FeedbackLearner, LearningPoint
from .performance_optimizer import PerformanceOptimizer, PerformanceMetric
from .knowledge_updater import KnowledgeUpdater, KnowledgeUpdate


@dataclass
class EvolutionState:
    """进化状态"""
    state_id: str  # 状态ID
    generation: int  # 进化代数
    timestamp: datetime  # 时间戳
    learning_progress: float  # 学习进度 0-1
    performance_score: float  # 性能分数 0-1
    knowledge_completeness: float  # 知识完整性 0-1
    overall_fitness: float  # 适应度 0-1
    active_tasks: List[str]  # 活跃任务
    completed_tasks: List[str]  # 已完成任务
    metadata: Dict[str, Any] = None  # 元数据


class EvolutionEngine:
    """
    进化引擎
    协调各个进化组件，实现系统自我进化
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化进化引擎

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 初始化子组件
        self.feedback_learner = FeedbackLearner(config)
        self.performance_optimizer = PerformanceOptimizer(config)
        self.knowledge_updater = KnowledgeUpdater(config)

        # 进化状态
        self.evolution_states: List[EvolutionState] = []
        self.current_generation = 0
        self.last_evolution_time = datetime.now()

        # 进化参数
        self.evolution_interval = config.get('evolution_interval', 3600)  # 1小时
        self.min_fitness_improvement = config.get('min_fitness_improvement', 0.05)
        self.max_stagnation_generations = config.get('max_stagnation_generations', 10)
        self.auto_evolve = config.get('auto_evolve', True)

        # 任务队列
        self.task_queue: List[Dict[str, Any]] = []
        self.running_tasks: Dict[str, asyncio.Task] = {}

    async def add_feedback(self, session_id: str, user_id: str, query: str,
                        response: str, rating: float, category: str,
                        comment: str = "", metadata: Dict[str, Any] = None):
        """
        添加用户反馈

        Args:
            session_id: 会话ID
            user_id: 用户ID
            query: 用户查询
            response: 助手响应
            rating: 用户评分 0-5
            category: 反馈类别
            comment: 评论内容
            metadata: 元数据
        """
        # 添加到反馈学习器
        self.feedback_learner.add_feedback(
            session_id=session_id,
            user_id=user_id,
            query=query,
            response=response,
            rating=rating,
            category=category,
            comment=comment,
            metadata=metadata
        )

        # 提取学习点并更新知识
        self._extract_learning_points(query, response, rating, category)

        # 更新性能指标
        self._update_performance_metrics(rating, category)

        # 触发进化检查
        if self.auto_evolve:
            await self._check_evolution_trigger()

        self.logger.info(f"处理反馈: 用户{user_id}, 评分{rating}")

    def _extract_learning_points(self, query: str, response: str,
                             rating: float, category: str):
        """
        从反馈中提取学习点

        Args:
            query: 用户查询
            response: 助手响应
            rating: 用户评分
            category: 反馈类别
        """
        # 根据评分和分类提取学习点
        if rating <= 2.0:  # 低评分
            if category == 'accuracy':
                insight = f"用户指出'{query[:50]}...'相关的信息不准确"
                self.knowledge_updater.add_knowledge_update(
                    knowledge_type='correction',
                    topic=query[:50],
                    content=f"需要更正：{response[:100]}",
                    confidence=0.8,
                    importance=0.7,
                    metadata={'category': 'accuracy', 'source': 'feedback'}
                )
            elif category == 'relevance':
                insight = f"用户认为对'{query[:50]}...'的回答不相关"
                self.knowledge_updater.add_knowledge_update(
                    knowledge_type='adjustment',
                    topic='relevance',
                    content=f"需要调整回答相关性，更好地理解用户意图",
                    confidence=0.9,
                    importance=0.8,
                    metadata={'category': 'relevance', 'source': 'feedback'}
                )

    def _update_performance_metrics(self, rating: float, category: str):
        """
        更新性能指标

        Args:
            rating: 用户评分
            category: 反馈类别
        """
        # 评分转化为性能指标
        if category == 'accuracy':
            metric_name = 'accuracy_score'
            value = rating / 5.0
        elif category == 'relevance':
            metric_name = 'relevance_score'
            value = rating / 5.0
        else:
            metric_name = 'user_satisfaction'
            value = rating / 5.0

        self.performance_optimizer.record_metric(
            name=metric_name,
            value=value,
            unit="score",
            threshold=0.8
        )

    async def _check_evolution_trigger(self):
        """
        检查是否触发进化
        """
        # 检查时间间隔
        time_since_last_evolution = (
            datetime.now() - self.last_evolution_time
        ).total_seconds()

        if time_since_last_evolution >= self.evolution_interval:
            await self.trigger_evolution()

    async def trigger_evolution(self, force: bool = False) -> Dict[str, Any]:
        """
        触发进化过程

        Args:
            force: 是否强制进化

        Returns:
            Dict[str, Any]: 进化结果
        """
        self.logger.info("触发进化过程")

        # 检查是否应该进化
        if not force:
            last_state = self.evolution_states[-1] if self.evolution_states else None
            if last_state:
                # 检查是否停滞
                generations_since_improvement = (
                    self.current_generation - last_state.generation
                )

                if generations_since_improvement < self.max_stagnation_generations:
                    return {
                        'status': 'skipped',
                        'reason': '性能仍在改善中，无需进化',
                        'last_state': last_state.state_id
                    }

        # 执行进化
        evolution_result = await self._execute_evolution()

        # 记录进化状态
        self.last_evolution_time = datetime.now()
        self.current_generation += 1

        # 创建新的进化状态
        state = EvolutionState(
            state_id=f"evo_{self.current_generation}",
            generation=self.current_generation,
            timestamp=datetime.now(),
            learning_progress=evolution_result.get('learning_progress', 0),
            performance_score=evolution_result.get('performance_score', 0),
            knowledge_completeness=evolution_result.get('knowledge_completeness', 0),
            overall_fitness=evolution_result.get('overall_fitness', 0),
            active_tasks=[t['task_id'] for t in evolution_result.get('active_tasks', [])],
            completed_tasks=evolution_result.get('completed_tasks', []),
            metadata={
                'evolution_type': evolution_result.get('evolution_type', 'scheduled'),
                'improvements': evolution_result.get('improvements', [])
            }
        )

        self.evolution_states.append(state)

        self.logger.info(f"进化完成: 第{self.current_generation}代, 适应度={state.overall_fitness:.2f}")

        return {
            'status': 'completed',
            'state_id': state.state_id,
            'generation': state.generation,
            'result': evolution_result
        }

    async def _execute_evolution(self) -> Dict[str, Any]:
        """
        执行进化过程

        Returns:
            Dict[str, Any]: 进化结果
        """
        # 并行执行各个组件的进化任务
        tasks = [
            self._evolve_learning(),
            self._evolve_performance(),
            self._evolve_knowledge()
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 整合结果
        evolution_result = {
            'evolution_type': 'scheduled',
            'learning_progress': results[0] if isinstance(results[0], float) else 0,
            'performance_score': results[1] if isinstance(results[1], float) else 0,
            'knowledge_completeness': results[2] if isinstance(results[2], float) else 0,
            'improvements': [],
            'active_tasks': [],
            'completed_tasks': []
        }

        # 计算整体适应度
        evolution_result['overall_fitness'] = self._calculate_fitness(evolution_result)

        # 生成改进措施
        evolution_result['improvements'] = self._generate_improvements(evolution_result)

        return evolution_result

    async def _evolve_learning(self) -> float:
        """
        进化学习系统

        Returns:
            float: 学习进度 0-1
        """
        # 获取学习状态
        learning_status = self.feedback_learner.get_learning_status()

        # 计算学习进度
        learning_progress = 0.0

        # 1. 反馈数量
        total_feedbacks = learning_status['total_feedbacks']
        if total_feedbacks > 100:
            learning_progress += 0.3
        elif total_feedbacks > 50:
            learning_progress += 0.2
        elif total_feedbacks > 10:
            learning_progress += 0.1

        # 2. 学习点质量
        learning_point_success_rate = learning_status['learning_point_success_rate']
        learning_progress += learning_point_success_rate * 0.3

        # 3. 改进率
        improvement_rate = learning_status['improvement_rate']
        if improvement_rate > 0:
            learning_progress += 0.2
        else:
            learning_progress -= 0.1

        return min(1.0, max(0.0, learning_progress))

    async def _evolve_performance(self) -> float:
        """
        进化性能系统

        Returns:
            float: 性能分数 0-1
        """
        # 获取性能报告
        performance_report = self.performance_optimizer.get_performance_report()

        # 计算性能分数
        performance_score = 0.0

        # 1. 整体状态
        overall_status = performance_report['overall_status']
        if overall_status == 'good':
            performance_score += 0.4
        elif overall_status == 'needs_attention':
            performance_score += 0.2

        # 2. 指标表现
        metric_summary = performance_report.get('metrics', {})
        for metric_name, summary in metric_summary.items():
            if summary.get('threshold'):
                current = summary.get('current', 0)
                threshold = summary.get('threshold')
                if current <= threshold:
                    performance_score += 0.1
                else:
                    performance_score -= 0.05

        # 3. 优化历史
        optimization_history = performance_report.get('optimization_history', [])
        successful_optimizations = sum(1 for opt in optimization_history if opt.get('status') == 'completed')
        if successful_optimizations > 10:
            performance_score += 0.2
        elif successful_optimizations > 5:
            performance_score += 0.1

        return min(1.0, max(0.0, performance_score))

    async def _evolve_knowledge(self) -> float:
        """
        进化知识系统

        Returns:
            float: 知识完整性 0-1
        """
        # 获取知识统计
        knowledge_data = self.knowledge_updater.export_knowledge()
        statistics = knowledge_data.get('statistics', {})

        # 计算知识完整性
        knowledge_completeness = 0.0

        # 1. 更新数量
        total_updates = statistics.get('total_updates', 0)
        if total_updates > 1000:
            knowledge_completeness += 0.3
        elif total_updates > 500:
            knowledge_completeness += 0.2
        elif total_updates > 100:
            knowledge_completeness += 0.1

        # 2. 验证比例
        validated_updates = statistics.get('validated_updates', 0)
        validation_ratio = validated_updates / total_updates if total_updates > 0 else 0
        knowledge_completeness += validation_ratio * 0.3

        # 3. 趋势和模式发现
        total_trends = statistics.get('total_trends', 0)
        total_patterns = statistics.get('total_patterns', 0)
        if total_trends > 10 and total_patterns > 10:
            knowledge_completeness += 0.3
        elif total_trends > 5 and total_patterns > 5:
            knowledge_completeness += 0.2

        return min(1.0, max(0.0, knowledge_completeness))

    def _calculate_fitness(self, evolution_result: Dict[str, Any]) -> float:
        """
        计算适应度

        Args:
            evolution_result: 进化结果

        Returns:
            float: 适应度 0-1
        """
        # 加权计算
        weights = {
            'learning_progress': 0.35,
            'performance_score': 0.35,
            'knowledge_completeness': 0.30
        }

        fitness = sum(
            weights.get(key, 0) * evolution_result.get(key, 0)
            for key in weights.keys()
        )

        return fitness

    def _generate_improvements(self, evolution_result: Dict[str, Any]) -> List[str]:
        """
        生成改进措施

        Args:
            evolution_result: 进化结果

        Returns:
            List[str]: 改进措施列表
        """
        improvements = []

        # 1. 基于学习进度生成改进
        if evolution_result['learning_progress'] < 0.5:
            improvements.append("加强反馈收集和分析，提高学习效率")

        # 2. 基于性能分数生成改进
        if evolution_result['performance_score'] < 0.5:
            improvements.append("优化系统性能，解决关键瓶颈")

        # 3. 基于知识完整性生成改进
        if evolution_result['knowledge_completeness'] < 0.5:
            improvements.append("扩大知识库覆盖，验证现有知识")

        # 4. 整合各组件的建议
        learning_recommendations = self.feedback_learner.get_recommendations()
        for rec in learning_recommendations:
            improvements.append(rec.get('description', ''))

        # 5. 限制建议数量
        improvements = [imp for imp in improvements if imp][:10]

        return improvements

    def get_evolution_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        获取进化历史

        Args:
            limit: 返回数量

        Returns:
            List[Dict[str, Any]]: 进化历史
        """
        states = self.evolution_states[-limit:] if limit else self.evolution_states

        return [
            {
                'state_id': state.state_id,
                'generation': state.generation,
                'timestamp': state.timestamp.isoformat(),
                'learning_progress': state.learning_progress,
                'performance_score': state.performance_score,
                'knowledge_completeness': state.knowledge_completeness,
                'overall_fitness': state.overall_fitness,
                'active_tasks': state.active_tasks,
                'completed_tasks': state.completed_tasks,
                'metadata': state.metadata
            }
            for state in reversed(states)
        ]

    def get_evolution_dashboard(self) -> Dict[str, Any]:
        """
        获取进化仪表板数据

        Returns:
            Dict[str, Any]: 仪表板数据
        """
        # 获取各组件的状态
        learning_status = self.feedback_learner.get_learning_status()
        performance_report = self.performance_optimizer.get_performance_report()
        knowledge_data = self.knowledge_updater.export_knowledge()

        # 获取进化趋势
        evolution_history = self.get_evolution_history(20)

        # 计算趋势
        fitness_trend = []
        for state in evolution_history:
            fitness_trend.append(state['overall_fitness'])

        return {
            'current_generation': self.current_generation,
            'last_evolution_time': self.last_evolution_time.isoformat(),
            'next_evolution_scheduled': (
                self.last_evolution_time +
                timedelta(seconds=self.evolution_interval)
            ).isoformat(),
            'components': {
                'learning': learning_status,
                'performance': performance_report,
                'knowledge': knowledge_data.get('statistics', {})
            },
            'evolution_trend': {
                'fitness': fitness_trend,
                'current_fitness': fitness_trend[-1] if fitness_trend else 0,
                'improvement': (
                    fitness_trend[-1] - fitness_trend[0]
                    if len(fitness_trend) >= 2 else 0
                )
            },
            'recommendations': self._generate_improvements({
                'learning_progress': learning_status['average_rating'] / 5,
                'performance_score': performance_report.get('overall_status', 'good') == 'good',
                'knowledge_completeness': knowledge_data.get('statistics', {}).get('total_updates', 0) / 1000
            })
        }

    def export_evolution_data(self) -> Dict[str, Any]:
        """
        导出进化数据

        Returns:
            Dict[str, Any]: 进化数据
        """
        return {
            'export_timestamp': datetime.now().isoformat(),
            'current_generation': self.current_generation,
            'evolution_states': [
                {
                    'state_id': state.state_id,
                    'generation': state.generation,
                    'timestamp': state.timestamp.isoformat(),
                    'learning_progress': state.learning_progress,
                    'performance_score': state.performance_score,
                    'knowledge_completeness': state.knowledge_completeness,
                    'overall_fitness': state.overall_fitness,
                    'active_tasks': state.active_tasks,
                    'completed_tasks': state.completed_tasks,
                    'metadata': state.metadata
                }
                for state in self.evolution_states
            ],
            'learning_data': self.feedback_learner.export_learning_data(),
            'performance_data': self.performance_optimizer.export_performance_data(),
            'knowledge_data': self.knowledge_updater.export_knowledge()
        }