"""
反馈学习器
基于用户反馈持续学习和优化系统性能
"""

import json
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict
import logging

try:
    import numpy as np
except ImportError:
    np = None
try:
    from sklearn.metrics import classification_report, confusion_matrix
except ImportError:
    classification_report = None
    confusion_matrix = None


@dataclass
class Feedback:
    """用户反馈"""
    feedback_id: str  # 反馈ID
    session_id: str  # 会话ID
    user_id: str  # 用户ID
    query: str  # 用户查询
    response: str  # 助手响应
    rating: float  # 用户评分 0-5
    category: str  # 反馈类别：accuracy, relevance, clarity, helpfulness
    comment: str  # 评论内容
    timestamp: datetime  # 反馈时间
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class LearningPoint:
    """学习点"""
    point_id: str  # 学习点ID
    topic: str  # 学习主题
    insight: str  # 洞察内容
    confidence: float  # 置信度 0-1
    importance: float  # 重要性 0-1
    created_at: datetime  # 创建时间
    validation_count: int = 0  # 验证次数
    success_count: int = 0  # 成功次数
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class LearningEpisode:
    """学习回合"""
    episode_id: str  # 回合ID
    timestamp: datetime  # 时间戳
    feedback_count: int  # 反馈数量
    learning_points: List[str]  # 学习点ID列表
    improvements: List[str]  # 改进措施
    performance_delta: Dict[str, float]  # 性能变化


class FeedbackLearner:
    """
    反馈学习器
    从用户反馈中学习，持续优化系统
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化反馈学习器

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 存储后端
        self.storage_backend = config.get('storage_backend', 'memory')
        self.data_file = config.get('data_file', 'feedback_learning.json')

        # 内存存储
        self.feedbacks: List[Feedback] = []
        self.learning_points: Dict[str, LearningPoint] = {}
        self.learning_episodes: List[LearningEpisode] = []

        # 性能指标
        self.performance_metrics = {
            'average_rating': 0.0,
            'rating_distribution': defaultdict(int),
            'category_scores': defaultdict(list),
            'improvement_rate': 0.0
        }

        # 学习参数
        self.learning_rate = config.get('learning_rate', 0.01)
        self.min_feedback_for_learning = config.get('min_feedback', 10)
        self.confidence_threshold = config.get('confidence_threshold', 0.7)

        # 加载历史数据
        self._load_data()

    def add_feedback(self, session_id: str, user_id: str, query: str,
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
        feedback = Feedback(
            feedback_id=f"fb_{datetime.now().timestamp()}_{user_id}",
            session_id=session_id,
            user_id=user_id,
            query=query,
            response=response,
            rating=rating,
            category=category,
            comment=comment,
            timestamp=datetime.now(),
            metadata=metadata or {}
        )

        self.feedbacks.append(feedback)
        self._update_performance_metrics(feedback)

        # 检查是否达到学习阈值
        if len(self.feedbacks) >= self.min_feedback_for_learning:
            self._learning_cycle()

        # 保存数据
        self._save_data()

        self.logger.info(f"添加反馈: 用户{user_id}, 评分{rating}, 类别{category}")

    def _update_performance_metrics(self, feedback: Feedback):
        """
        更新性能指标

        Args:
            feedback: 反馈对象
        """
        # 更新平均评分
        if self.feedbacks:
            ratings = [f.rating for f in self.feedbacks]
            self.performance_metrics['average_rating'] = np.mean(ratings)

        # 更新评分分布
        rating_range = int(feedback.rating)
        self.performance_metrics['rating_distribution'][rating_range] += 1

        # 更新分类分数
        self.performance_metrics['category_scores'][feedback.category].append(feedback.rating)

    def _learning_cycle(self):
        """
        执行学习循环
        分析反馈，生成学习点和改进措施
        """
        self.logger.info("开始学习循环")

        # 1. 分析反馈模式
        patterns = self._analyze_feedback_patterns()

        # 2. 生成学习点
        learning_points = self._generate_learning_points(patterns)

        # 3. 生成改进措施
        improvements = self._generate_improvements(patterns)

        # 4. 创建学习回合
        episode = LearningEpisode(
            episode_id=f"ep_{datetime.now().timestamp()}",
            timestamp=datetime.now(),
            feedback_count=len(self.feedbacks),
            learning_points=[lp.point_id for lp in learning_points],
            improvements=improvements,
            performance_delta=self._calculate_performance_delta()
        )

        self.learning_episodes.append(episode)

        # 5. 更新知识库
        self._update_knowledge_base(learning_points)

        # 6. 清理旧反馈（保留最近1000条）
        if len(self.feedbacks) > 1000:
            self.feedbacks = self.feedbacks[-1000:]

        self.logger.info(f"学习循环完成，生成{len(learning_points)}个学习点")

    def _analyze_feedback_patterns(self) -> Dict[str, Any]:
        """
        分析反馈模式

        Returns:
            Dict[str, Any]: 反馈模式
        """
        patterns = {
            'low_rating_patterns': [],
            'category_issues': defaultdict(list),
            'comment_themes': defaultdict(int),
            'temporal_patterns': defaultdict(list)
        }

        # 分析低评分模式
        low_ratings = [f for f in self.feedbacks if f.rating <= 2.0]
        for feedback in low_ratings:
            patterns['low_rating_patterns'].append({
                'category': feedback.category,
                'query': feedback.query[:100],  # 前100个字符
                'comment': feedback.comment
            })

        # 分析分类问题
        for feedback in self.feedbacks:
            if feedback.rating < 3.0:
                patterns['category_issues'][feedback.category].append({
                    'user_id': feedback.user_id,
                    'rating': feedback.rating,
                    'comment': feedback.comment
                })

        # 分析评论主题（简单关键词提取）
        for feedback in self.feedbacks:
            if feedback.comment:
                words = feedback.comment.lower().split()
                for word in words:
                    if len(word) > 3:  # 过滤短词
                        patterns['comment_themes'][word] += 1

        # 分析时间模式
        for feedback in self.feedbacks:
            hour = feedback.timestamp.hour
            patterns['temporal_patterns'][hour].append(feedback.rating)

        return patterns

    def _generate_learning_points(self, patterns: Dict[str, Any]) -> List[LearningPoint]:
        """
        生成学习点

        Args:
            patterns: 反馈模式

        Returns:
            List[LearningPoint]: 学习点列表
        """
        learning_points = []

        # 基于低评分模式生成学习点
        for pattern in patterns['low_rating_patterns'][:10]:  # 限制数量
            category = pattern['category']

            if category == 'accuracy':
                insight = f"需要提高{pattern['query'][:50]}相关信息的准确性"
            elif category == 'relevance':
                insight = f"需要更好地理解用户意图，提高回答相关性"
            elif category == 'clarity':
                insight = f"需要简化表达，使回答更清晰易懂"
            else:  # helpfulness
                insight = f"需要提供更实用的建议和解决方案"

            learning_point = LearningPoint(
                point_id=f"lp_{datetime.now().timestamp()}_{len(learning_points)}",
                topic=category,
                insight=insight,
                confidence=0.8,
                importance=0.7,
                created_at=datetime.now(),
                metadata={
                    'pattern_type': 'low_rating',
                    'source_query': pattern['query']
                }
            )
            learning_points.append(learning_point)

        # 基于分类问题生成学习点
        for category, issues in patterns['category_issues'].items():
            if len(issues) >= 3:  # 至少3个问题才算
                insight = f"在{category}方面存在{len(issues)}个需要改进的问题"
                learning_point = LearningPoint(
                    point_id=f"lp_{datetime.now().timestamp()}_{len(learning_points)}",
                    topic=category,
                    insight=insight,
                    confidence=0.9,
                    importance=0.8,
                    created_at=datetime.now(),
                    metadata={
                        'pattern_type': 'category_issue',
                        'issue_count': len(issues)
                    }
                )
                learning_points.append(learning_point)

        return learning_points

    def _generate_improvements(self, patterns: Dict[str, Any]) -> List[str]:
        """
        生成改进措施

        Args:
            patterns: 反馈模式

        Returns:
            List[str]: 改进措施列表
        """
        improvements = []

        # 基于分类问题生成改进措施
        category_issues = patterns['category_issues']
        if 'accuracy' in category_issues and len(category_issues['accuracy']) >= 3:
            improvements.append("加强信息验证机制，确保提供的信息准确可靠")

        if 'relevance' in category_issues and len(category_issues['relevance']) >= 3:
            improvements.append("优化意图识别算法，提高对用户需求的理解精度")

        if 'clarity' in category_issues and len(category_issues['clarity']) >= 3:
            improvements.append("调整回答生成策略，使用更简洁清晰的表达方式")

        if 'helpfulness' in category_issues and len(category_issues['helpfulness']) >= 3:
            improvements.append("增强实用建议生成能力，提供更具体的解决方案")

        # 基于评论主题生成改进措施
        top_themes = sorted(
            patterns['comment_themes'].items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]

        theme_improvements = {
            '不好': '改进整体回答质量',
            '不相关': '提高回答与问题的相关性',
            '太长': '提供简洁的回答版本',
            '不理解': '增强对复杂问题的理解能力',
            '错误': '加强事实核查机制'
        }

        for theme, count in top_themes:
            if count >= 3 and theme in theme_improvements:
                improvement = theme_improvements[theme]
                if improvement not in improvements:
                    improvements.append(improvement)

        return improvements

    def _calculate_performance_delta(self) -> Dict[str, float]:
        """
        计算性能变化

        Returns:
            Dict[str, float]: 性能变化
        """
        if len(self.learning_episodes) == 0:
            return {'average_rating': 0.0}

        # 获取最近的学习回合
        recent_episodes = self.learning_episodes[-5:]
        if len(recent_episodes) < 2:
            return {'average_rating': 0.0}

        # 计算变化
        prev_avg = self.performance_metrics['average_rating'] - self.learning_rate * 10
        current_avg = self.performance_metrics['average_rating']

        return {
            'average_rating': current_avg - prev_avg,
            'feedback_count': len(self.feedbacks) - recent_episodes[0].feedback_count
        }

    def _update_knowledge_base(self, learning_points: List[LearningPoint]):
        """
        更新知识库

        Args:
            learning_points: 学习点列表
        """
        for lp in learning_points:
            self.learning_points[lp.point_id] = lp

        # 限制学习点数量
        if len(self.learning_points) > 500:
            # 移除验证次数多但成功率低的学习点
            sorted_points = sorted(
                self.learning_points.items(),
                key=lambda x: x[1].validation_count / (x[1].success_count + 1)
            )
            # 移除最差的50个
            for i in range(50):
                del self.learning_points[sorted_points[i][0]]

    def validate_learning_points(self, feedback_data: List[Dict[str, Any]]) -> List[str]:
        """
        验证学习点

        Args:
            feedback_data: 反馈数据

        Returns:
            List[str]: 验证通过的学习点ID
        """
        validated_points = []

        for feedback in feedback_data:
            feedback_rating = feedback.get('rating', 0)

            # 查找相关的学习点
            for lp_id, lp in self.learning_points.items():
                # 如果相关（基于主题或类别）
                if (lp.topic == feedback.get('category') or
                    lp.topic in feedback.get('query', '')):
                    # 验证学习点
                    lp.validation_count += 1
                    if feedback_rating >= 4.0:
                        lp.success_count += 1
                        validated_points.append(lp_id)

        return validated_points

    def get_learning_status(self) -> Dict[str, Any]:
        """
        获取学习状态

        Returns:
            Dict[str, Any]: 学习状态信息
        """
        # 计算学习点成功率
        valid_points = [
            lp for lp in self.learning_points.values()
            if lp.validation_count > 0
        ]

        if valid_points:
            success_rates = [lp.success_count / lp.validation_count for lp in valid_points]
            avg_success_rate = np.mean(success_rates)
        else:
            avg_success_rate = 0.0

        # 计算改进率
        if len(self.learning_episodes) >= 2:
            improvement = (
                self.learning_episodes[-1].performance_delta.get('average_rating', 0)
            )
        else:
            improvement = 0.0

        return {
            'total_feedbacks': len(self.feedbacks),
            'learning_points_count': len(self.learning_points),
            'learning_episodes_count': len(self.learning_episodes),
            'average_rating': self.performance_metrics['average_rating'],
            'rating_distribution': dict(self.performance_metrics['rating_distribution']),
            'category_scores': {
                cat: np.mean(scores)
                for cat, scores in self.performance_metrics['category_scores'].items()
            },
            'learning_point_success_rate': avg_success_rate,
            'improvement_rate': improvement,
            'last_learning_episode': (
                self.learning_episodes[-1].timestamp.isoformat()
                if self.learning_episodes else None
            )
        }

    def get_recommendations(self) -> List[Dict[str, Any]]:
        """
        获取改进建议

        Returns:
            List[Dict[str, Any]]: 改进建议列表
        """
        recommendations = []

        # 基于评分分布生成建议
        low_rating_count = sum(
            count for rating, count
            in self.performance_metrics['rating_distribution'].items()
            if rating <= 2
        )

        if low_rating_count > len(self.feedbacks) * 0.2:
            recommendations.append({
                'type': 'quality_improvement',
                'priority': 'high',
                'title': '提高回答质量',
                'description': '低评分反馈比例较高，需要提高回答的准确性、相关性和清晰度'
            })

        # 基于分类分数生成建议
        category_scores = {
            cat: np.mean(scores)
            for cat, scores in self.performance_metrics['category_scores'].items()
        }

        low_categories = [
            cat for cat, score in category_scores.items()
            if score < 3.0
        ]

        if low_categories:
            recommendations.append({
                'type': 'category_focused',
                'priority': 'medium',
                'title': '改进薄弱环节',
                'description': f"在{', '.join(low_categories)}方面需要重点改进"
            })

        # 基于学习点生成建议
        important_points = [
            lp for lp in self.learning_points.values()
            if lp.importance > 0.8
        ]

        if important_points:
            recommendations.append({
                'type': 'learning_point',
                'priority': 'high',
                'title': '关键学习点',
                'description': f"需要关注{len(important_points)}个关键学习点",
                'points': [lp.insight for lp in important_points[:5]]
            })

        return recommendations

    def export_learning_data(self) -> Dict[str, Any]:
        """
        导出学习数据

        Returns:
            Dict[str, Any]: 学习数据
        """
        return {
            'export_timestamp': datetime.now().isoformat(),
            'performance_metrics': self.performance_metrics,
            'learning_status': self.get_learning_status(),
            'recommendations': self.get_recommendations(),
            'learning_points': [
                {
                    'point_id': lp.point_id,
                    'topic': lp.topic,
                    'insight': lp.insight,
                    'confidence': lp.confidence,
                    'importance': lp.importance,
                    'validation_count': lp.validation_count,
                    'success_count': lp.success_count,
                    'created_at': lp.created_at.isoformat()
                }
                for lp in self.learning_points.values()
            ],
            'learning_episodes': [
                {
                    'episode_id': ep.episode_id,
                    'timestamp': ep.timestamp.isoformat(),
                    'feedback_count': ep.feedback_count,
                    'learning_points_count': len(ep.learning_points),
                    'improvements_count': len(ep.improvements),
                    'performance_delta': ep.performance_delta
                }
                for ep in self.learning_episodes
            ]
        }

    def _save_data(self):
        """保存数据到文件"""
        if self.storage_backend == 'file':
            try:
                data = {
                    'feedbacks': [
                        {
                            'feedback_id': f.feedback_id,
                            'session_id': f.session_id,
                            'user_id': f.user_id,
                            'query': f.query,
                            'response': f.response,
                            'rating': f.rating,
                            'category': f.category,
                            'comment': f.comment,
                            'timestamp': f.timestamp.isoformat(),
                            'metadata': f.metadata
                        }
                        for f in self.feedbacks
                    ],
                    'learning_points': [
                        {
                            'point_id': lp.point_id,
                            'topic': lp.topic,
                            'insight': lp.insight,
                            'confidence': lp.confidence,
                            'importance': lp.importance,
                            'created_at': lp.created_at.isoformat(),
                            'validation_count': lp.validation_count,
                            'success_count': lp.success_count,
                            'metadata': lp.metadata
                        }
                        for lp in self.learning_points.values()
                    ],
                    'learning_episodes': [
                        {
                            'episode_id': ep.episode_id,
                            'timestamp': ep.timestamp.isoformat(),
                            'feedback_count': ep.feedback_count,
                            'learning_points': ep.learning_points,
                            'improvements': ep.improvements,
                            'performance_delta': ep.performance_delta
                        }
                        for ep in self.learning_episodes
                    ],
                    'performance_metrics': self.performance_metrics
                }

                with open(self.data_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

            except Exception as e:
                self.logger.error(f"保存数据失败: {str(e)}")

    def _load_data(self):
        """从文件加载数据"""
        if self.storage_backend == 'file':
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # 加载反馈
                for fb_data in data.get('feedbacks', []):
                    self.feedbacks.append(Feedback(
                        feedback_id=fb_data['feedback_id'],
                        session_id=fb_data['session_id'],
                        user_id=fb_data['user_id'],
                        query=fb_data['query'],
                        response=fb_data['response'],
                        rating=fb_data['rating'],
                        category=fb_data['category'],
                        comment=fb_data['comment'],
                        timestamp=datetime.fromisoformat(fb_data['timestamp']),
                        metadata=fb_data.get('metadata', {})
                    ))

                # 加载学习点
                for lp_data in data.get('learning_points', []):
                    self.learning_points[lp_data['point_id']] = LearningPoint(
                        point_id=lp_data['point_id'],
                        topic=lp_data['topic'],
                        insight=lp_data['insight'],
                        confidence=lp_data['confidence'],
                        importance=lp_data['importance'],
                        created_at=datetime.fromisoformat(lp_data['created_at']),
                        validation_count=lp_data['validation_count'],
                        success_count=lp_data['success_count'],
                        metadata=lp_data.get('metadata', {})
                    )

                # 加载学习回合
                for ep_data in data.get('learning_episodes', []):
                    self.learning_episodes.append(LearningEpisode(
                        episode_id=ep_data['episode_id'],
                        timestamp=datetime.fromisoformat(ep_data['timestamp']),
                        feedback_count=ep_data['feedback_count'],
                        learning_points=ep_data['learning_points'],
                        improvements=ep_data['improvements'],
                        performance_delta=ep_data['performance_delta']
                    ))

                # 加载性能指标
                if 'performance_metrics' in data:
                    self.performance_metrics = data['performance_metrics']

            except FileNotFoundError:
                pass
            except Exception as e:
                self.logger.error(f"加载数据失败: {str(e)}")