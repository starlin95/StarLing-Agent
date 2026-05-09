"""
性能优化器
持续优化系统性能，识别瓶颈并提供优化方案
"""

import json
import time
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict
import logging

try:
    import numpy as np
except ImportError:
    np = None


@dataclass
class PerformanceMetric:
    """性能指标"""
    metric_id: str  # 指标ID
    name: str  # 指标名称
    value: float  # 当前值
    unit: str  # 单位
    timestamp: datetime  # 记录时间
    threshold: float  # 阈值
    trend: str = "stable"  # 趋势：improving, stable, degrading
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class PerformanceBottleneck:
    """性能瓶颈"""
    bottleneck_id: str  # 瓶颈ID
    component: str  # 组件名称
    issue: str  # 问题描述
    severity: str  # 严重程度：low, medium, high, critical
    impact: str  # 影响范围
    detected_at: datetime  # 检测时间
    suggestions: List[str] = field(default_factory=list)  # 优化建议
    status: str = "open"  # 状态：open, in_progress, resolved
    resolved_at: Optional[datetime] = None  # 解决时间


@dataclass
class OptimizationAction:
    """优化操作"""
    action_id: str  # 操作ID
    action_type: str  # 操作类型：cache, parallel, simplify, scale
    component: str  # 目标组件
    description: str  # 描述
    priority: int  # 优先级 1-5
    estimated_improvement: float  # 预估改进百分比
    effort: str  # 实施难度：easy, medium, hard
    status: str = "pending"  # 状态：pending, scheduled, in_progress, completed
    created_at: datetime = field(default_factory=datetime.now)  # 创建时间


class PerformanceOptimizer:
    """
    性能优化器
    监控和优化系统性能
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化性能优化器

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 性能指标存储
        self.metrics: Dict[str, List[PerformanceMetric]] = defaultdict(list)

        # 瓶颈和优化操作
        self.bottlenecks: List[PerformanceBottleneck] = []
        self.optimization_actions: List[OptimizationAction] = []

        # 性能阈值配置
        self.thresholds = config.get('performance_thresholds', {
            'response_time': 5.0,  # 秒
            'error_rate': 0.05,  # 5%
            'memory_usage': 0.8,  # 80%
            'cpu_usage': 0.7,  # 70%
            'cache_hit_rate': 0.8,  # 80%
            'concurrent_requests': 100
        })

        # 优化参数
        self.optimization_interval = config.get('optimization_interval', 300)  # 5分钟
        self.metric_retention = config.get('metric_retention', 7 * 24 * 60 * 60)  # 7天
        self.auto_optimize = config.get('auto_optimize', True)

        # 组件性能映射
        self.component_metrics = {
            'agent': ['response_time', 'accuracy', 'confidence'],
            'memory': ['cache_hit_rate', 'query_time', 'storage_time'],
            'evolution': ['learning_rate', 'improvement_rate'],
            'execution': ['tool_success_rate', 'task_completion_time'],
            'ui': ['page_load_time', 'interaction_response_time']
        }

    def record_metric(self, name: str, value: float, unit: str = "ms",
                    threshold: float = None, metadata: Dict[str, Any] = None):
        """
        记录性能指标

        Args:
            name: 指标名称
            value: 指标值
            unit: 单位
            threshold: 阈值
            metadata: 元数据
        """
        # 使用配置的阈值
        if threshold is None and name in self.thresholds:
            threshold = self.thresholds[name]

        # 计算趋势
        trend = self._calculate_trend(name, value)

        metric = PerformanceMetric(
            metric_id=f"met_{name}_{datetime.now().timestamp()}",
            name=name,
            value=value,
            unit=unit,
            timestamp=datetime.now(),
            threshold=threshold if threshold else value * 2,  # 默认阈值为当前值的两倍
            trend=trend,
            metadata=metadata or {}
        )

        self.metrics[name].append(metric)

        # 清理旧指标
        self._cleanup_old_metrics()

        # 检查是否超过阈值
        if threshold and value > threshold:
            self._detect_bottleneck(metric)

        self.logger.debug(f"记录性能指标: {name}={value}{unit}")

    def _calculate_trend(self, name: str, value: float) -> str:
        """
        计算指标趋势

        Args:
            name: 指标名称
            value: 当前值

        Returns:
            str: 趋势
        """
        if name not in self.metrics or len(self.metrics[name]) < 2:
            return "stable"

        # 获取最近的10个值
        recent_values = [m.value for m in self.metrics[name][-10:]]

        # 计算趋势
        values_array = np.array(recent_values)
        slope = np.polyfit(range(len(values_array)), values_array, 1)[0]

        # 根据斜率判断趋势
        # 对于响应时间，正斜率表示恶化
        # 对于成功率，正斜率表示改善
        if 'time' in name or 'usage' in name:
            if slope > 0.1:
                return "degrading"
            elif slope < -0.1:
                return "improving"
            else:
                return "stable"
        else:  # 对于率类指标（如成功率）
            if slope > 0.01:
                return "improving"
            elif slope < -0.01:
                return "degrading"
            else:
                return "stable"

    def _detect_bottleneck(self, metric: PerformanceMetric):
        """
        检测性能瓶颈

        Args:
            metric: 性能指标
        """
        # 检查是否已经有类似的未解决瓶颈
        for bottleneck in self.bottlenecks:
            if (bottleneck.component == metric.name and
                bottleneck.status != "resolved"):
                return

        # 确定严重程度
        if metric.value > metric.threshold * 2:
            severity = "critical"
        elif metric.value > metric.threshold * 1.5:
            severity = "high"
        elif metric.value > metric.threshold * 1.2:
            severity = "medium"
        else:
            severity = "low"

        # 确定影响范围
        component = self._find_component_for_metric(metric.name)
        impact = self._determine_impact(component, severity)

        # 生成优化建议
        suggestions = self._generate_optimization_suggestions(metric, component)

        # 创建瓶颈记录
        bottleneck = PerformanceBottleneck(
            bottleneck_id=f"bt_{datetime.now().timestamp()}",
            component=component,
            issue=f"{metric.name}超出阈值: {metric.value}{metric.unit} > {metric.threshold}{metric.unit}",
            severity=severity,
            impact=impact,
            detected_at=datetime.now(),
            suggestions=suggestions
        )

        self.bottlenecks.append(bottleneck)
        self.logger.warning(f"检测到瓶颈: {bottleneck.issue}")

    def _find_component_for_metric(self, metric_name: str) -> str:
        """
        查找指标对应的组件

        Args:
            metric_name: 指标名称

        Returns:
            str: 组件名称
        """
        for component, metrics in self.component_metrics.items():
            if metric_name in metrics:
                return component
        return "unknown"

    def _determine_impact(self, component: str, severity: str) -> str:
        """
        确定影响范围

        Args:
            component: 组件名称
            severity: 严重程度

        Returns:
            str: 影响范围
        """
        severity_impact = {
            'critical': '严重影响用户体验',
            'high': '显著影响用户体验',
            'medium': '影响用户体验',
            'low': '轻微影响用户体验'
        }

        component_impact = {
            'agent': '影响所有用户交互',
            'memory': '影响数据访问速度',
            'evolution': '影响系统学习能力',
            'execution': '影响任务执行效率',
            'ui': '影响用户界面响应'
        }

        return f"{severity_impact.get(severity, '')}，{component_impact.get(component, '')}"

    def _generate_optimization_suggestions(self, metric: PerformanceMetric,
                                        component: str) -> List[str]:
        """
        生成优化建议

        Args:
            metric: 性能指标
            component: 组件名称

        Returns:
            List[str]: 优化建议
        """
        suggestions = []

        # 基于指标类型生成建议
        if 'time' in metric.name:
            suggestions.extend([
                "考虑使用缓存减少计算时间",
                "优化算法和数据结构",
                "增加并行处理能力"
            ])
        elif 'rate' in metric.name:
            suggestions.extend([
                "增加缓存大小或TTL",
                "预加载常用数据",
                "优化查询语句"
            ])
        elif 'usage' in metric.name:
            suggestions.extend([
                "增加资源配额",
                "优化内存使用策略",
                "实施资源回收机制"
            ])

        # 基于组件生成建议
        if component == 'agent':
            suggestions.append("优化意图识别和任务分解算法")
        elif component == 'memory':
            suggestions.append("增加缓存层，使用更快的存储")
        elif component == 'execution':
            suggestions.append("优化工具调用流程，实现并行执行")

        return suggestions[:5]  # 限制建议数量

    def optimize_performance(self, metrics: Dict[str, Any]):
        """
        优化性能

        Args:
            metrics: 性能指标字典
        """
        self.logger.info("开始性能优化")

        # 记录所有指标
        for name, value in metrics.items():
            unit = "ms" if "time" in name else ""
            self.record_metric(name, value, unit)

        # 分析性能
        analysis = self.analyze_performance()

        # 生成优化计划
        optimization_plan = self._generate_optimization_plan(analysis)

        # 执行自动优化
        if self.auto_optimize:
            self._execute_auto_optimization(optimization_plan)

        return {
            'analysis': analysis,
            'optimization_plan': optimization_plan
        }

    def analyze_performance(self) -> Dict[str, Any]:
        """
        分析性能

        Returns:
            Dict[str, Any]: 性能分析结果
        """
        analysis = {
            'overall_status': 'good',
            'metric_summary': {},
            'trends': {},
            'bottlenecks': [],
            'recommendations': []
        }

        # 分析各指标
        for metric_name, metric_list in self.metrics.items():
            if not metric_list:
                continue

            recent = metric_list[-10:]
            values = [m.value for m in recent]

            # 统计信息
            summary = {
                'current': values[-1] if values else 0,
                'average': np.mean(values),
                'min': np.min(values),
                'max': np.max(values),
                'std': np.std(values),
                'unit': recent[-1].unit if recent else ''
            }

            # 趋势
            trend = recent[-1].trend if recent else 'stable'

            # 阈值检查
            threshold = self.thresholds.get(metric_name, recent[-1].threshold if recent else 0)
            exceeds_threshold = summary['current'] > threshold if threshold else False

            analysis['metric_summary'][metric_name] = {
                **summary,
                'threshold': threshold,
                'exceeds_threshold': exceeds_threshold
            }

            analysis['trends'][metric_name] = trend

            # 如果超过阈值，影响整体状态
            if exceeds_threshold:
                analysis['overall_status'] = 'needs_attention'

        # 汇总瓶颈
        open_bottlenecks = [
            {
                'id': b.bottleneck_id,
                'component': b.component,
                'issue': b.issue,
                'severity': b.severity,
                'detected_at': b.detected_at.isoformat()
            }
            for b in self.bottlenecks
            if b.status == 'open'
        ]

        analysis['bottlenecks'] = open_bottlenecks

        if open_bottlenecks:
            critical_count = sum(1 for b in open_bottlenecks if b['severity'] == 'critical')
            if critical_count > 0:
                analysis['overall_status'] = 'critical'
            elif any(b['severity'] in ['high', 'critical'] for b in open_bottlenecks):
                analysis['overall_status'] = 'needs_improvement'

        # 生成建议
        analysis['recommendations'] = self._generate_recommendations(analysis)

        return analysis

    def _generate_optimization_plan(self, analysis: Dict[str, Any]) -> List[OptimizationAction]:
        """
        生成优化计划

        Args:
            analysis: 性能分析

        Returns:
            List[OptimizationAction]: 优化操作列表
        """
        actions = []

        # 基于瓶颈生成操作
        for bottleneck in analysis.get('bottlenecks', []):
            if bottleneck['severity'] in ['high', 'critical']:
                action = OptimizationAction(
                    action_id=f"opt_{datetime.now().timestamp()}_{len(actions)}",
                    action_type=self._determine_action_type(bottleneck['issue']),
                    component=bottleneck['component'],
                    description=f"解决瓶颈: {bottleneck['issue']}",
                    priority=5 if bottleneck['severity'] == 'critical' else 4,
                    estimated_improvement=20.0,
                    effort='medium'
                )
                actions.append(action)

        # 基于指标趋势生成操作
        for metric_name, trend in analysis.get('trends', {}).items():
            if trend == 'degrading' and metric_name not in [b['component'] for b in analysis.get('bottlenecks', [])]:
                action = OptimizationAction(
                    action_id=f"opt_{datetime.now().timestamp()}_{len(actions)}",
                    action_type='monitor',
                    component=metric_name,
                    description=f"监控并优化{metric_name}的下降趋势",
                    priority=2,
                    estimated_improvement=10.0,
                    effort='easy'
                )
                actions.append(action)

        return actions

    def _determine_action_type(self, issue: str) -> str:
        """
        确定优化操作类型

        Args:
            issue: 问题描述

        Returns:
            str: 操作类型
        """
        if 'cache' in issue.lower() or 'rate' in issue.lower():
            return 'cache'
        elif 'time' in issue.lower():
            return 'parallel'
        elif 'memory' in issue.lower() or 'usage' in issue.lower():
            return 'scale'
        else:
            return 'simplify'

    def _generate_recommendations(self, analysis: Dict[str, Any]) -> List[str]:
        """
        生成优化建议

        Args:
            analysis: 性能分析

        Returns:
            List[str]: 建议列表
        """
        recommendations = []

        # 基于整体状态生成建议
        status = analysis.get('overall_status', 'good')
        if status == 'critical':
            recommendations.append("立即采取行动解决关键瓶颈")
        elif status == 'needs_improvement':
            recommendations.append("优先解决高严重度的瓶颈")
        elif status == 'needs_attention':
            recommendations.append("关注性能指标趋势，准备优化")

        # 基于具体指标生成建议
        for metric_name, summary in analysis.get('metric_summary', {}).items():
            if summary.get('exceeds_threshold'):
                threshold = summary.get('threshold', 0)
                current = summary.get('current', 0)
                recommendations.append(
                    f"{metric_name}超出阈值 ({current}{summary.get('unit','')} > {threshold})"
                )

        return recommendations[:10]  # 限制建议数量

    def _execute_auto_optimization(self, plan: List[OptimizationAction]):
        """
        执行自动优化

        Args:
            plan: 优化计划
        """
        for action in plan:
            if action.priority >= 4 and action.effort == 'easy':
                self._apply_optimization(action)

    def _apply_optimization(self, action: OptimizationAction):
        """
        应用优化操作

        Args:
            action: 优化操作
        """
        self.logger.info(f"应用优化: {action.description}")

        # 根据操作类型应用不同的优化策略
        if action.action_type == 'cache':
            # 缓存优化
            self._optimize_cache(action.component)
        elif action.action_type == 'parallel':
            # 并行化优化
            self._optimize_parallelization(action.component)
        elif action.action_type == 'scale':
            # 扩容优化
            self._optimize_scaling(action.component)
        elif action.action_type == 'simplify':
            # 简化优化
            self._optimize_simplification(action.component)

        # 更新操作状态
        action.status = 'completed'
        self.optimization_actions.append(action)

    def _optimize_cache(self, component: str):
        """优化缓存"""
        # 这里可以实现具体的缓存优化逻辑
        pass

    def _optimize_parallelization(self, component: str):
        """优化并行化"""
        # 这里可以实现具体的并行化优化逻辑
        pass

    def _optimize_scaling(self, component: str):
        """优化扩容"""
        # 这里可以实现具体的扩容优化逻辑
        pass

    def _optimize_simplification(self, component: str):
        """优化简化"""
        # 这里可以实现具体的简化优化逻辑
        pass

    def _cleanup_old_metrics(self):
        """清理旧的性能指标"""
        cutoff_time = datetime.now() - timedelta(seconds=self.metric_retention)

        for metric_name, metric_list in self.metrics.items():
            self.metrics[metric_name] = [
                m for m in metric_list
                if m.timestamp > cutoff_time
            ]

    def get_performance_report(self) -> Dict[str, Any]:
        """
        获取性能报告

        Returns:
            Dict[str, Any]: 性能报告
        """
        analysis = self.analyze_performance()

        return {
            'generated_at': datetime.now().isoformat(),
            'overall_status': analysis['overall_status'],
            'metrics': analysis['metric_summary'],
            'trends': analysis['trends'],
            'bottlenecks': analysis['bottlenecks'],
            'recommendations': analysis['recommendations'],
            'optimization_history': [
                {
                    'action_id': a.action_id,
                    'type': a.action_type,
                    'component': a.component,
                    'description': a.description,
                    'status': a.status,
                    'created_at': a.created_at.isoformat()
                }
                for a in self.optimization_actions
            ],
            'statistics': {
                'total_metrics': sum(len(m) for m in self.metrics.values()),
                'total_bottlenecks': len(self.bottlenecks),
                'total_optimizations': len(self.optimization_actions)
            }
        }

    def export_performance_data(self) -> Dict[str, Any]:
        """
        导出性能数据

        Returns:
            Dict[str, Any]: 性能数据
        """
        return {
            'export_timestamp': datetime.now().isoformat(),
            'metrics': {
                name: [
                    {
                        'metric_id': m.metric_id,
                        'name': m.name,
                        'value': m.value,
                        'unit': m.unit,
                        'timestamp': m.timestamp.isoformat(),
                        'threshold': m.threshold,
                        'trend': m.trend,
                        'metadata': m.metadata
                    }
                    for m in metric_list
                ]
                for name, metric_list in self.metrics.items()
            },
            'bottlenecks': [
                {
                    'bottleneck_id': b.bottleneck_id,
                    'component': b.component,
                    'issue': b.issue,
                    'severity': b.severity,
                    'impact': b.impact,
                    'detected_at': b.detected_at.isoformat(),
                    'suggestions': b.suggestions,
                    'status': b.status,
                    'resolved_at': b.resolved_at.isoformat() if b.resolved_at else None
                }
                for b in self.bottlenecks
            ],
            'optimizations': [
                {
                    'action_id': a.action_id,
                    'action_type': a.action_type,
                    'component': a.component,
                    'description': a.description,
                    'priority': a.priority,
                    'estimated_improvement': a.estimated_improvement,
                    'effort': a.effort,
                    'status': a.status,
                    'created_at': a.created_at.isoformat()
                }
                for a in self.optimization_actions
            ],
            'thresholds': self.thresholds
        }