"""
意图识别器
基于用户的输入，识别真实意图，是17步流程中的第4步
"""

import json
import re
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime

try:
    import anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False


@dataclass
class Intent:
    """意图数据结构"""
    type: str  # 意图类型：tech_advice, marketing_strategy, analysis, generation, etc.
    confidence: float  # 置信度 0-1
    entities: Dict[str, Any]  # 实体信息
    domain: str  # 领域：tech, marketing, cross_domain
    sub_intent: Optional[str] = None  # 子意图
    context_needed: List[str] = None  # 需要的上下文信息
    expected_output: str = ""  # 期望的输出类型

    def __post_init__(self):
        if self.context_needed is None:
            self.context_needed = []


class IntentRecognizer:
    """
    意图识别器
    使用LLM识别用户输入的真实意图
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化意图识别器

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 初始化LLM客户端
        self.llm_client = None
        if HAS_ANTHROPIC:
            api_key = config.get('llm', {}).get('api_key', '') if isinstance(config, dict) else ''
            if api_key:
                self.llm_client = anthropic.Anthropic(api_key=api_key)

        # 定义意图模板
        self.intent_templates = {
            'tech_advice': {
                'keywords': ['如何', '怎么', '方案', '架构', '技术', '实现', '开发', '设计'],
                'patterns': [
                    r'如何.*技术',
                    r'怎么.*实现',
                    r'.*方案.*设计',
                    r'.*架构.*设计'
                ]
            },
            'marketing_strategy': {
                'keywords': ['营销', '推广', '品牌', '市场', '用户', '增长', '转化', '策略'],
                'patterns': [
                    r'如何.*营销',
                    r'.*推广.*方案',
                    r'.*品牌.*策略',
                    r'.*市场.*分析'
                ]
            },
            'analysis': {
                'keywords': ['分析', '评估', '对比', '优缺点', '怎么样', '如何选择'],
                'patterns': [
                    r'.*分析.*',
                    r'.*评估.*',
                    r'.*对比.*',
                    r'.*.*怎么样'
                ]
            },
            'generation': {
                'keywords': ['生成', '创建', '制作', '写', '产出', '产出'],
                'patterns': [
                    r'生成.*',
                    r'创建.*',
                    r'制作.*',
                    r'写.*'
                ]
            },
            'information': {
                'keywords': ['什么是', '解释', '说明', '介绍', '定义'],
                'patterns': [
                    r'什么是.*',
                    r'解释.*',
                    r'说明.*',
                    r'介绍.*'
                ]
            }
        }

        # 领域分类
        self.domain_classifier = {
            'tech': ['技术', '开发', '编程', '架构', '系统', '代码', '算法'],
            'marketing': ['营销', '市场', '品牌', '用户', '推广', '销售', '转化']
        }

    async def recognize(self, query: str, context: Dict[str, Any]) -> Intent:
        """
        识别用户输入的意图

        Args:
            query: 用户输入
            context: 上下文信息

        Returns:
            Intent: 识别出的意图
        """
        self.logger.info(f"开始识别意图: {query}")

        # 第一步：基于规则预识别
        rule_based_intent = self._rule_based_recognition(query)

        # 第二步：使用LLM进行意图识别
        llm_intent = await self._llm_recognition(query, context)

        # 第三步：融合规则和LLM的结果
        final_intent = self._merge_intents(rule_based_intent, llm_intent)

        # 第四步：确定领域
        domain = self._determine_domain(final_intent, query)
        final_intent.domain = domain

        # 第五步：优化上下文信息
        final_intent = self._optimize_context(final_intent, context)

        self.logger.info(f"识别到意图: {final_intent.type} (置信度: {final_intent.confidence:.2f}, 领域: {final_intent.domain})")

        return final_intent

    def _rule_based_recognition(self, query: str) -> Intent:
        """
        基于规则的意图识别

        Args:
            query: 用户输入

        Returns:
            Intent: 规则识别的意图
        """
        query_lower = query.lower()

        # 计算各意图类型的匹配度
        intent_scores = {}

        for intent_type, template in self.intent_templates.items():
            score = 0

            # 关键词匹配
            for keyword in template['keywords']:
                if keyword.lower() in query_lower:
                    score += 1

            # 正则表达式匹配
            for pattern in template['patterns']:
                if re.search(pattern, query_lower, re.IGNORECASE):
                    score += 2

            intent_scores[intent_type] = score

        # 选择得分最高的意图
        best_intent = max(intent_scores, key=intent_scores.get)
        confidence = min(intent_scores[best_intent] / 3.0, 1.0)  # 归一化

        return Intent(
            type=best_intent,
            confidence=confidence,
            entities={},
            domain='unknown'
        )

    async def _llm_recognition(self, query: str, context: Dict[str, Any]) -> Intent:
        """
        使用LLM进行意图识别

        Args:
            query: 用户输入
            context: 上下文信息

        Returns:
            Intent: LLM识别的意图
        """
        try:
            if not self.llm_client:
                return Intent(type='unknown', confidence=0.0, entities={}, domain='unknown')

            # 构建提示词
            prompt = self._build_intent_recognition_prompt(query, context)

            # 调用LLM
            response = self.llm_client.messages.create(
                model=self.config.get('llm', {}).get('model', 'claude-3-opus-20240229') if isinstance(self.config, dict) else 'claude-3-opus-20240229',
                max_tokens=1000,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )

            # 解析响应
            intent_data = self._parse_llm_response(response.content[0].text)

            return Intent(
                type=intent_data.get('type', 'unknown'),
                confidence=intent_data.get('confidence', 0.5),
                entities=intent_data.get('entities', {}),
                domain=intent_data.get('domain', 'unknown'),
                sub_intent=intent_data.get('sub_intent'),
                context_needed=intent_data.get('context_needed', []),
                expected_output=intent_data.get('expected_output', '')
            )

        except Exception as e:
            self.logger.error(f"LLM意图识别失败: {str(e)}")
            # 返回默认意图
            return Intent(
                type='unknown',
                confidence=0.0,
                entities={},
                domain='unknown'
            )

    def _build_intent_recognition_prompt(self, query: str, context: Dict[str, Any]) -> str:
        """
        构建意图识别的提示词

        Args:
            query: 用户输入
            context: 上下文信息

        Returns:
            str: 提示词
        """
        history_text = ""
        if 'history' in context and context['history']:
            history_text = "最近的对话历史:\n" + "\n".join(
                [f"用户: {h['query']}\n助手: {h['response']}" for h in context['history'][-3:]]
            )

        prompt = f"""
请分析以下用户输入的意图，并按照JSON格式返回分析结果。

用户输入: "{query}"

{history_text}

请从以下维度分析：
1. 意图类型 (type):
   - tech_advice: 技术建议、架构设计、技术选型
   - marketing_strategy: 营销策略、市场分析、品牌推广
   - analysis: 数据分析、方案评估、对比分析
   - generation: 内容生成、代码生成、方案创建
   - information: 信息查询、概念解释
   - cross_domain: 跨领域综合需求

2. 置信度 (confidence): 0-1之间的数值，表示判断的置信度

3. 实体信息 (entities): 提取的关键信息，如技术名称、行业、目标等

4. 领域 (domain): tech, marketing, 或 cross_domain

5. 子意图 (sub_intent): 更具体的意图描述

6. 需要的上下文 (context_needed): 列出需要额外了解的信息

7. 期望的输出 (expected_output): 期望的输出格式或内容类型

请以JSON格式返回:
{{
    "type": "意图类型",
    "confidence": 0.8,
    "entities": {{"key": "value"}},
    "domain": "领域",
    "sub_intent": "子意图描述",
    "context_needed": ["信息1", "信息2"],
    "expected_output": "期望的输出"
}}
"""
        return prompt

    def _parse_llm_response(self, response_text: str) -> Dict[str, Any]:
        """
        解析LLM的响应文本

        Args:
            response_text: LLM响应文本

        Returns:
            Dict: 解析后的意图数据
        """
        try:
            # 尝试提取JSON部分
            json_start = response_text.find('{')
            json_end = response_text.rfind('}') + 1

            if json_start != -1 and json_end != -1:
                json_str = response_text[json_start:json_end]
                return json.loads(json_str)
            else:
                # 如果没有找到JSON，进行简单解析
                return {
                    'type': 'unknown',
                    'confidence': 0.5,
                    'entities': {},
                    'domain': 'unknown',
                    'sub_intent': None,
                    'context_needed': [],
                    'expected_output': ''
                }

        except json.JSONDecodeError:
            self.logger.error("解析LLM响应失败，使用默认值")
            return {
                'type': 'unknown',
                'confidence': 0.5,
                'entities': {},
                'domain': 'unknown',
                'sub_intent': None,
                'context_needed': [],
                'expected_output': ''
            }

    def _merge_intents(self, rule_based: Intent, llm_based: Intent) -> Intent:
        """
        融合规则和LLM的识别结果

        Args:
            rule_based: 规则识别的意图
            llm_based: LLM识别的意图

        Returns:
            Intent: 融合后的意图
        """
        # 如果LLM置信度较高，以LLM为准
        if llm_based.confidence > 0.7:
            return llm_based

        # 如果规则识别置信度较高，以规则为准
        if rule_based.confidence > 0.7:
            return rule_based

        # 都不高时，取置信度较高的
        if rule_based.confidence >= llm_based.confidence:
            # 合并实体信息
            rule_based.entities.update(llm_based.entities)
            return rule_based
        else:
            # 合并实体信息
            llm_based.entities.update(rule_based.entities)
            return llm_based

    def _determine_domain(self, intent: Intent, query: str) -> str:
        """
        确定意图的领域

        Args:
            intent: 意图对象
            query: 用户输入

        Returns:
            str: 领域 (tech, marketing, cross_domain)
        """
        query_lower = query.lower()

        # 检查技术关键词
        tech_keywords = self.domain_classifier['tech']
        tech_score = sum(1 for keyword in tech_keywords if keyword in query_lower)

        # 检查营销关键词
        marketing_keywords = self.domain_classifier['marketing']
        marketing_score = sum(1 for keyword in marketing_keywords if keyword in query_lower)

        # 如果两个领域都有提及，则是跨领域
        if tech_score > 0 and marketing_score > 0:
            return 'cross_domain'

        # 根据得分决定主要领域
        if tech_score > marketing_score:
            return 'tech'
        elif marketing_score > tech_score:
            return 'marketing'
        else:
            # 根据意图类型判断
            if intent.type in ['tech_advice', 'generation'] and 'tech' in intent.type:
                return 'tech'
            elif intent.type in ['marketing_strategy']:
                return 'marketing'
            else:
                return 'unknown'

    def _optimize_context(self, intent: Intent, context: Dict[str, Any]) -> Intent:
        """
        优化上下文信息

        Args:
            intent: 意图对象
            context: 上下文信息

        Returns:
            Intent: 优化后的意图
        """
        # 根据意图类型添加需要的上下文
        if intent.type == 'tech_advice':
            intent.context_needed.extend(['项目规模', '技术栈', '预算', '时间限制'])
        elif intent.type == 'marketing_strategy':
            intent.context_needed.extend(['目标用户', '预算', '行业', '时间范围'])

        # 如果用户已经有历史记录，减少对某些上下文的需求
        if 'history' in context and context['history']:
            intent.context_needed = [
                item for item in intent.context_needed
                if not any(item in h.get('query', '') for h in context['history'])
            ]

        return intent