"""
结果整合器
整合工具执行的结果与上下文，生成最终回答，是17步流程中的第15步：结合工具结果与上下文
"""

import json
import re
import logging
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime

from ..memory.session_memory import SessionMemory
from ..memory.global_memory import GlobalMemory
from ..memory.reincarnation_memory import ReincarnationMemory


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
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class FinalResponse:
    """最终回答"""
    content: str  # 回答内容
    confidence: float  # 整体置信度
    format: str  # 输出格式：text, json, markdown
    sources: List[str] = field(default_factory=list)  # 信息来源
    insights: List[Dict[str, Any]] = field(default_factory=list)  # 关键洞察
    recommendations: List[Dict[str, Any]] = field(default_factory=list)  # 建议
    next_steps: List[str] = field(default_factory=list)  # 后续步骤
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


class ResultIntegrator:
    """
    结果整合器
    整合工具执行的结果，结合上下文生成最终回答
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化结果整合器

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 回答模板
        self.response_templates = {
            'tech_advice': {
                'success': """
# 技术建议方案

## 执行摘要
{summary}

## 详细分析
{analysis}

## 技术方案
{solution}

## 实施步骤
{steps}

## 风险提示
{risks}

## 总结建议
{recommendations}
                """,
                'partial': """
# 技术建议方案（部分结果）

## 已完成部分
{completed}

## 部分结果
{partial}

## 建议
{suggestions}
                """
            },
            'marketing_strategy': {
                'success': """
# 营销策略方案

## 执行摘要
{summary}

## 市场分析
{market_analysis}

## 目标用户
{target_users}

## 营销策略
{strategy}

## 实施计划
{plan}

## 预期效果
{results}
                """,
                'partial': """
# 营销策略方案（部分结果）

## 已完成分析
{completed}

## 部分建议
{partial}

## 下一步行动
{next_steps}
                """
            },
            'analysis': {
                'success': """
# 分析报告

## 执行摘要
{summary}

## 数据概览
{data_overview}

## 关键发现
{findings}

## 分析结论
{conclusions}

## 建议
{recommendations}
                """
            },
            'generation': {
                'success': """
# 生成结果

## 执行摘要
{summary}

## 生成内容
{content}

## 质量评估
{quality}

## 后续建议
{suggestions}
                """
            }
        }

        # 成功标准模板
        self.success_criteria = {
            'tech_advice': [
                '技术方案可行',
                '步骤清晰明确',
                '考虑了潜在风险',
                '提供了实施建议'
            ],
            'marketing_strategy': [
                '市场分析全面',
                '目标用户明确',
                '策略具体可行',
                'ROI预测合理'
            ],
            'analysis': [
                '数据收集完整',
                '分析方法正确',
                '结论有理有据',
                '建议切实可行'
            ],
            'generation': [
                '内容符合要求',
                '结构清晰',
                '内容质量高',
                '可以直接使用'
            ]
        }

    async def integrate(self, tool_results: List[ToolResult],
                       context: Dict[str, Any]) -> FinalResponse:
        """
        整合工具结果，生成最终回答

        Args:
            tool_results: 工具执行结果列表
            context: 上下文信息

        Returns:
            FinalResponse: 最终回答
        """
        self.logger.info("开始整合工具结果")

        # 分析工具结果
        analysis = self._analyze_results(tool_results)

        # 生成摘要
        summary = self._generate_summary(analysis, context)

        # 确定回答类型和格式
        response_type = self._determine_response_type(analysis)
        response_format = self._determine_output_format(response_type)

        # 获取回答模板
        template = self.response_templates.get(response_type, {}).get(
            'success',
            self.response_templates['tech_advice']['success']
        )

        # 填充模板
        if response_type in ['tech_advice', 'marketing_strategy']:
            response_content = await self._fill_strategy_template(
                template, analysis, context
            )
        else:
            response_content = await self._fill_general_template(
                template, analysis, context
            )

        # 生成回答内容
        final_response = FinalResponse(
            content=response_content,
            confidence=analysis['overall_confidence'],
            format=response_format,
            sources=analysis['sources'],
            insights=analysis['insights'],
            recommendations=analysis['recommendations'],
            next_steps=self._generate_next_steps(analysis),
            metadata={
                'response_type': response_type,
                'tool_results_count': len(tool_results),
                'execution_time': analysis['total_execution_time'],
                'generated_at': datetime.now().isoformat()
            }
        )

        # 质量检查
        final_response = self._quality_check(final_response)

        self.logger.info(f"完成结果整合，置信度: {final_response.confidence:.2f}")

        return final_response

    def _analyze_results(self, tool_results: List[ToolResult]) -> Dict[str, Any]:
        """
        分析工具执行结果

        Args:
            tool_results: 工具执行结果列表

        Returns:
            Dict[str, Any]: 分析结果
        """
        analysis = {
            'success_count': 0,
            'failed_count': 0,
            'partial_count': 0,
            'total_execution_time': 0,
            'overall_confidence': 0.0,
            'sources': [],
            'insights': [],
            'recommendations': [],
            'error_messages': [],
            'results_by_type': {}
        }

        # 统计执行状态
        for result in tool_results:
            analysis['total_execution_time'] += result.execution_time

            if result.status == 'success':
                analysis['success_count'] += 1
            elif result.status == 'failed':
                analysis['failed_count'] += 1
                if result.error:
                    analysis['error_messages'].append(result.error)
            else:
                analysis['partial_count'] += 1

            # 计算整体置信度
            analysis['overall_confidence'] += result.confidence

            # 收集信息来源
            analysis['sources'].append(result.tool_name)

            # 分析结果类型
            result_type = self._classify_result(result)
            if result_type not in analysis['results_by_type']:
                analysis['results_by_type'][result_type] = []
            analysis['results_by_type'][result_type].append(result)

        # 计算平均置信度
        if tool_results:
            analysis['overall_confidence'] /= len(tool_results)

        # 生成洞察和建议
        analysis['insights'] = self._generate_insights(analysis)
        analysis['recommendations'] = self._generate_recommendations(analysis)

        return analysis

    def _classify_result(self, result: ToolResult) -> str:
        """
        分类结果类型

        Args:
            result: 工具结果

        Returns:
            str: 结果类型
        """
        # 根据工具名称和结果内容分类
        if 'analysis' in result.tool_name.lower():
            return 'analysis'
        elif 'generation' in result.tool_name.lower():
            return 'generation'
        elif 'plan' in result.tool_name.lower():
            return 'planning'
        elif 'research' in result.tool_name.lower():
            return 'research'
        else:
            return 'general'

    def _generate_summary(self, analysis: Dict[str, Any],
                        context: Dict[str, Any]) -> str:
        """
        生成摘要

        Args:
            analysis: 分析结果
            context: 上下文信息

        Returns:
            str: 摘要内容
        """
        total_tasks = analysis['success_count'] + analysis['failed_count'] + analysis['partial_count']

        summary_parts = [
            f"总共执行了 {total_tasks} 个任务",
            f"成功: {analysis['success_count']}, 失败: {analysis['failed_count']}, 部分成功: {analysis['partial_count']}"
        ]

        if analysis['overall_confidence'] > 0.8:
            summary_parts.append("结果置信度高，可以信任")
        elif analysis['overall_confidence'] > 0.5:
            summary_parts.append("结果置信度中等，建议验证")
        else:
            summary_parts.append("结果置信度较低，需要谨慎使用")

        if context.get('intent') == 'tech_advice':
            summary_parts.append("技术方案已生成，包含架构设计和实施建议")
        elif context.get('intent') == 'marketing_strategy':
            summary_parts.append("营销策略已制定，包含市场分析和推广方案")

        return "\n".join(summary_parts)

    def _determine_response_type(self, analysis: Dict[str, Any]) -> str:
        type_order = ['tech_advice', 'marketing_strategy', 'analysis', 'generation']
        for t in type_order:
            if t in analysis.get('results_by_type', {}):
                return t
        if analysis['failed_count'] > analysis['success_count']:
            return 'error'
        return 'analysis'

    def _determine_output_format(self, response_type: str) -> str:
        """
        确定输出格式

        Args:
            response_type: 回答类型

        Returns:
            str: 输出格式
        """
        format_map = {
            'tech_advice': 'markdown',
            'marketing_strategy': 'markdown',
            'analysis': 'markdown',
            'generation': 'text',
            'error': 'text'
        }
        return format_map.get(response_type, 'text')

    async def _fill_strategy_template(self, template: str,
                                    analysis: Dict[str, Any],
                                    context: Dict[str, Any]) -> str:
        """
        填充策略模板

        Args:
            template: 模板字符串
            analysis: 分析结果
            context: 上下文信息

        Returns:
            str: 填充后的内容
        """
        # 提取关键信息
        intent = context.get('intent', 'unknown')
        summary = self._generate_summary(analysis, context)

        # 根据意图类型提取不同的信息
        if intent == 'tech_advice':
            analysis_part = self._extract_tech_analysis(analysis)
            solution_part = self._extract_tech_solution(analysis)
            steps_part = self._extract_tech_steps(analysis)
            risks_part = self._extract_tech_risks(analysis)

            return template.format(
                summary=summary,
                analysis=analysis_part,
                solution=solution_part,
                steps=steps_part,
                risks=risks_part,
                recommendations=self._format_recommendations(analysis['recommendations'])
            )

        elif intent == 'marketing_strategy':
            market_part = self._extract_market_analysis(analysis)
            strategy_part = self._extract_marketing_strategy(analysis)
            plan_part = self._extract_marketing_plan(analysis)

            return template.format(
                summary=summary,
                market_analysis=market_part,
                target_users="基于分析的目标用户画像",
                strategy=strategy_part,
                plan=plan_part,
                results=self._format_results(analysis)
            )

        return template.format(
            summary=summary,
            analysis="分析结果",
            solution="解决方案",
            steps="实施步骤",
            risks="风险提示",
            recommendations="建议"
        )

    async def _fill_general_template(self, template: str,
                                   analysis: Dict[str, Any],
                                   context: Dict[str, Any]) -> str:
        """
        填充通用模板

        Args:
            template: 模板字符串
            analysis: 分析结果
            context: 上下文信息

        Returns:
            str: 填充后的内容
        """
        summary = self._generate_summary(analysis, context)
        data_overview = self._extract_data_overview(analysis)
        findings = self._extract_findings(analysis)
        conclusions = self._extract_conclusions(analysis)

        return template.format(
            summary=summary,
            data_overview=data_overview,
            findings=self._format_insights(findings),
            conclusions=conclusions,
            recommendations=self._format_recommendations(analysis['recommendations'])
        )

    def _extract_tech_analysis(self, analysis: Dict[str, Any]) -> str:
        """提取技术分析部分"""
        analysis_parts = []

        for result in analysis['results_by_type'].get('analysis', []):
            if result.status == 'success':
                analysis_parts.append(f"- {result.task_id}: {result.result}")

        return "\n".join(analysis_parts) if analysis_parts else "暂无技术分析"

    def _extract_tech_solution(self, analysis: Dict[str, Any]) -> str:
        """提取技术方案部分"""
        solution_parts = []

        for result in analysis['results_by_type'].get('planning', []):
            if result.status == 'success':
                solution_parts.append(f"## {result.task_id}\n{result.result}")

        return "\n\n".join(solution_parts) if solution_parts else "暂无技术方案"

    def _extract_tech_steps(self, analysis: Dict[str, Any]) -> str:
        """提取技术步骤部分"""
        steps_parts = []

        for result in analysis['results_by_type'].get('generation', []):
            if result.status == 'success':
                steps_parts.append(f"1. {result.task_id}: {result.result}")

        return "\n".join(steps_parts) if steps_parts else "暂无实施步骤"

    def _extract_tech_risks(self, analysis: Dict[str, Any]) -> str:
        """提取技术风险部分"""
        risks = analysis['error_messages']
        if risks:
            return "## 识别的风险\n- " + "\n- ".join(risks)
        return "## 风险提示\n暂无明显风险"

    def _extract_market_analysis(self, analysis: Dict[str, Any]) -> str:
        """提取市场分析部分"""
        market_parts = []

        for result in analysis['results_by_type'].get('analysis', []):
            if 'market' in result.tool_name.lower():
                market_parts.append(f"### {result.tool_name}\n{result.result}")

        return "\n\n".join(market_parts) if market_parts else "市场分析中"

    def _extract_marketing_strategy(self, analysis: Dict[str, Any]) -> str:
        """提取营销策略部分"""
        strategy_parts = []

        for result in analysis['results_by_type'].get('planning', []):
            if 'marketing' in result.tool_name.lower():
                strategy_parts.append(f"### {result.tool_name}\n{result.result}")

        return "\n\n".join(strategy_parts) if strategy_parts else "营销策略制定中"

    def _extract_marketing_plan(self, analysis: Dict[str, Any]) -> str:
        """提取营销计划部分"""
        plan_parts = []

        for result in analysis['results_by_type'].get('generation', []):
            plan_parts.append(f"- {result.tool_name}: 执行{result.execution_time}秒")

        return "\n".join(plan_parts) if plan_parts else "执行计划制定中"

    def _extract_data_overview(self, analysis: Dict[str, Any]) -> str:
        """提取数据概览部分"""
        return f"分析了{len(analysis['results_by_type'])}类结果，总执行时间{analysis['total_execution_time']}秒"

    def _extract_findings(self, analysis: Dict[str, Any]) -> List[str]:
        """提取关键发现"""
        findings = []

        for insight in analysis['insights']:
            findings.append(f"- {insight.get('title', '')}: {insight.get('description', '')}")

        return findings if findings else ["暂无显著发现"]

    def _extract_conclusions(self, analysis: Dict[str, Any]) -> str:
        """提取分析结论"""
        if analysis['overall_confidence'] > 0.8:
            return "分析结果可靠，可以基于此做出决策"
        elif analysis['overall_confidence'] > 0.5:
            return "分析结果有一定参考价值，建议结合其他信息"
        else:
            return "分析结果置信度较低，需要进一步验证"

    def _generate_insights(self, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """生成关键洞察"""
        insights = []

        # 基于成功的结果生成洞察
        for result_type, results in analysis['results_by_type'].items():
            for result in results:
                if result.status == 'success':
                    insight = {
                        'title': f"{result.tool_name}的发现",
                        'description': result.result,
                        'confidence': result.confidence,
                        'type': result_type
                    }
                    insights.append(insight)

        # 生成综合洞察
        if analysis['success_count'] > analysis['failed_count']:
            insights.append({
                'title': '整体执行情况良好',
                'description': f'成功执行了{analysis["success_count"]}个任务',
                'confidence': analysis['overall_confidence'],
                'type': 'summary'
            })

        return insights

    def _generate_recommendations(self, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """生成建议"""
        recommendations = []

        # 基于错误信息生成建议
        if analysis['error_messages']:
            recommendations.append({
                'title': '错误处理建议',
                'content': '检查输入参数，确保工具正确配置',
                'priority': 'high'
            })

        # 基于部分成功生成建议
        if analysis['partial_count'] > 0:
            recommendations.append({
                'title': '优化建议',
                'content': '考虑分解复杂任务，分步骤执行',
                'priority': 'medium'
            })

        # 基于整体表现生成建议
        if analysis['overall_confidence'] < 0.5:
            recommendations.append({
                'title': '质量提升建议',
                'content': '提高工具选择精度，优化参数配置',
                'priority': 'high'
            })

        return recommendations

    def _generate_next_steps(self, analysis: Dict[str, Any]) -> List[str]:
        """生成后续步骤"""
        next_steps = []

        if analysis['failed_count'] > 0:
            next_steps.append("检查并修复失败的任务")

        if analysis['partial_count'] > 0:
            next_steps.append("完善部分完成的任务结果")

        if analysis['overall_confidence'] < 0.8:
            next_steps.append("获取更多信息以提高置信度")

        if not next_steps:
            next_steps.append("方案已准备就绪，可以开始实施")

        return next_steps

    def _format_insights(self, insights: List[str]) -> str:
        """格式化洞察"""
        return "\n".join([f"- {insight}" for insight in insights])

    def _format_recommendations(self, recommendations: List[Dict[str, Any]]) -> str:
        """格式化建议"""
        formatted = []
        for rec in recommendations:
            formatted.append(f"### {rec['title']}\n{rec['content']}")
        return "\n\n".join(formatted)

    def _format_results(self, analysis: Dict[str, Any]) -> str:
        """格式化结果"""
        result_parts = [
            f"执行任务数: {len(analysis['results_by_type'])}",
            f"成功任务数: {analysis['success_count']}",
            f"平均置信度: {analysis['overall_confidence']:.2f}"
        ]
        return "\n".join(result_parts)

    def _quality_check(self, response: FinalResponse) -> FinalResponse:
        """
        质量检查

        Args:
            response: 初步回答

        Returns:
            FinalResponse: 经过质量检查的回答
        """
        # 检查回答内容是否为空
        if not response.content.strip():
            response.content = "抱歉，未能生成有效回答。请提供更多信息或调整查询。"
            response.confidence = 0.0

        # 检查置信度
        elif response.confidence < 0.3:
            response.content += "\n\n⚠️ 注意：结果置信度较低，建议谨慎使用。"
            response.confidence = 0.3

        # 检查长度
        if len(response.content) < 50:
            response.content += "\n\n如需更多信息，请提供更具体的查询。"

        return response