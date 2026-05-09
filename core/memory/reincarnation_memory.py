"""
转世记忆
跨会话的长期记忆，存储用户偏好、行为模式和学习历史，支持持续优化
"""

import json
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict
import logging

try:
    import pandas as pd
except ImportError:
    pd = None
try:
    import numpy as np
except ImportError:
    np = None
try:
    from sklearn.cluster import KMeans
except ImportError:
    KMeans = None
try:
    from sklearn.preprocessing import StandardScaler
except ImportError:
    StandardScaler = None


@dataclass
class UserProfile:
    """用户画像"""
    user_id: str  # 用户ID
    username: Optional[str] = None  # 用户名
    created_at: datetime = field(default_factory=datetime.now)  # 创建时间
    last_interaction: datetime = field(default_factory=datetime.now)  # 最后交互时间
    interaction_count: int = 0  # 交互次数
    total_processing_time: float = 0.0  # 总处理时间
    average_confidence: float = 0.0  # 平均置信度
    preferred_domains: List[str] = field(default_factory=list)  # 偏好的领域
    learning_style: str = "balanced"  # 学习风格：visual, auditory, kinesthetic, balanced
    complexity_tolerance: str = "medium"  # 复杂度容忍度：low, medium, high
    communication_preference: str = "detailed"  # 通信偏好：simple, detailed, structured
    usage_patterns: Dict[str, Any] = field(default_factory=dict)  # 使用模式
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class BehaviorPattern:
    """行为模式"""
    user_id: str  # 用户ID
    pattern_type: str  # 模式类型：query, response, timing, preference
    pattern_id: str  # 模式ID
    pattern_data: Dict[str, Any]  # 模式数据
    confidence: float  # 置信度
    created_at: datetime = field(default_factory=datetime.now)  # 创建时间
    last_updated: datetime = field(default_factory=datetime.now)  # 最后更新时间
    usage_count: int = 0  # 使用次数
    success_rate: float = 0.0  # 成功率


@dataclass
class LearningRecord:
    """学习记录"""
    user_id: str  # 用户ID
    interaction_id: str  # 交互ID
    query_type: str  # 查询类型
    query_content: str  # 查询内容
    response_type: str  # 响应类型
    response_content: str  # 响应内容
    success: bool  # 是否成功
    satisfaction: float  # 满意度 0-5
    timestamp: datetime = field(default_factory=datetime.now)  # 时间戳
    learning_points: List[str] = field(default_factory=list)  # 学习点
    feedback: str = ""  # 反馈内容
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


class ReincarnationMemory:
    """
    转世记忆管理
    管理跨会话的长期记忆，支持用户学习和持续优化
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化转世记忆

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 存储后端
        self.storage_backend = config.get('storage_backend', 'postgres')
        self.connection = None

        # 内存缓存
        self.user_profiles: Dict[str, UserProfile] = {}
        self.behavior_patterns: Dict[str, List[BehaviorPattern]] = defaultdict(list)
        self.learning_records: List[LearningRecord] = []

        # 配置参数
        self.max_learning_records = config.get('max_learning_records', 10000)
        self.pattern_detection_threshold = config.get('pattern_threshold', 0.7)
        self.clustering_n_init = config.get('clustering_n_init', 10)

        # 初始化数据库连接
        self._initialize_storage()

    def _initialize_storage(self):
        """初始化存储后端"""
        if self.storage_backend == 'postgres':
            # 这里可以初始化PostgreSQL连接
            pass
        elif self.storage_backend == 'file':
            # 使用文件存储
            self.data_file = self.config.get('data_file', 'reincarnation_memory.json')
            self._load_from_file()
        else:
            raise ValueError(f"不支持的存储后端: {self.storage_backend}")

    def update_profile(self, user_id: str, interaction: Dict[str, Any]):
        """
        更新用户画像

        Args:
            user_id: 用户ID
            interaction: 交互数据
        """
        # 如果用户不存在，创建新画像
        if user_id not in self.user_profiles:
            self.user_profiles[user_id] = UserProfile(user_id=user_id)

        profile = self.user_profiles[user_id]

        # 更新基本信息
        profile.last_interaction = datetime.now()
        profile.interaction_count += 1
        profile.total_processing_time += interaction.get('processing_time', 0)
        profile.average_confidence = (
            (profile.average_confidence * (profile.interaction_count - 1) +
             interaction.get('confidence', 0)) / profile.interaction_count
        )

        # 更新偏好领域
        domain = interaction.get('domain', 'general')
        if domain not in profile.preferred_domains:
            profile.preferred_domains.append(domain)
            # 保持只保留前3个最常访问的领域
            if len(profile.preferred_domains) > 3:
                profile.preferred_domains = profile.preferred_domains[-3:]

        # 更新使用模式
        if 'usage_patterns' not in profile:
            profile.usage_patterns = {}

        time_of_day = datetime.now().hour
        profile.usage_patterns.setdefault('time_distribution', {})[time_of_day] = \
            profile.usage_patterns.get('time_distribution', {}).get(time_of_day, 0) + 1

        # 保存到存储
        self._save_to_storage()

    def get_insights(self, user_id: str) -> Dict[str, Any]:
        """
        获取用户洞察

        Args:
            user_id: 用户ID

        Returns:
            Dict[str, Any]: 用户洞察
        """
        if user_id not in self.user_profiles:
            return {'error': '用户不存在'}

        profile = self.user_profiles[user_id]
        insights = {}

        # 基本信息
        insights['basic_info'] = {
            'user_id': profile.user_id,
            'interaction_count': profile.interaction_count,
            'total_processing_time': profile.total_processing_time,
            'average_confidence': profile.average_confidence,
            'created_at': profile.created_at.isoformat(),
            'last_interaction': profile.last_interaction.isoformat()
        }

        # 偏好分析
        insights['preferences'] = {
            'preferred_domains': profile.preferred_domains,
            'learning_style': profile.learning_style,
            'complexity_tolerance': profile.complexity_tolerance,
            'communication_preference': profile.communication_preference
        }

        # 使用模式
        insights['usage_patterns'] = profile.usage_patterns

        # 行为趋势
        insights['behavior_trends'] = self._analyze_behavior_trends(user_id)

        # 个性化建议
        insights['recommendations'] = self._generate_recommendations(user_id)

        return insights

    def _analyze_behavior_trends(self, user_id: str) -> Dict[str, Any]:
        """分析行为趋势"""
        trends = {}

        # 获取该用户的学习记录
        user_records = [r for r in self.learning_records if r.user_id == user_id]

        if not user_records:
            return trends

        # 时间趋势
        recent_records = [r for r in user_records if
                         r.timestamp > datetime.now() - timedelta(days=30)]

        if recent_records:
            # 分析查询类型趋势
            query_types = [r.query_type for r in recent_records]
            type_counts = pd.Series(query_types).value_counts().to_dict()
            trends['query_type_trends'] = type_counts

            # 分析满意度趋势
            satisfaction_scores = [r.satisfaction for r in recent_records]
            trends['satisfaction_trend'] = {
                'average': np.mean(satisfaction_scores),
                'recent_7_days': np.mean([r.satisfaction for r in recent_records[-7:]])
            }

        # 成功率分析
        success_rate = np.mean([r.success for r in user_records])
        trends['success_rate'] = success_rate

        return trends

    def _generate_recommendations(self, user_id: str) -> List[str]:
        """生成个性化建议"""
        profile = self.user_profiles.get(user_id)
        if not profile:
            return []

        recommendations = []

        # 基于学习风格的建议
        if profile.learning_style == 'visual':
            recommendations.append("用户偏好视觉化内容，建议增加图表和可视化元素")
        elif profile.learning_style == 'auditory':
            recommendations.append("用户偏好听觉学习，建议提供语音选项和口头解释")
        elif profile.learning_style == 'kinesthetic':
            recommendations.append("用户偏好实践学习，建议提供互动式学习体验")

        # 基于复杂度容忍度的建议
        if profile.complexity_tolerance == 'low':
            recommendations.append("用户偏好简单内容，建议避免过度复杂的解释")
        elif profile.complexity_tolerance == 'high':
            recommendations.append("用户能处理复杂内容，可以提供深入的技术细节")

        # 基于通信偏好的建议
        if profile.communication_preference == 'simple':
            recommendations.append("用户偏好简单直接的表达，避免冗长解释")
        elif profile.communication_preference == 'detailed':
            recommendations.append("用户偏好详细内容，可以提供深入的解释")
        elif profile.communication_preference == 'structured':
            recommendations.append("用户偏好结构化内容，建议使用标题列表等组织形式")

        # 基于使用模式的建议
        if 'time_distribution' in profile.usage_patterns:
            # 分析活跃时段
            hourly_counts = profile.usage_patterns['time_distribution']
            peak_hours = sorted(hourly_counts, key=hourly_counts.get, reverse=True)[:3]
            recommendations.append(f"用户主要在{peak_hours}时活跃，建议在这些时段推送重要内容")

        return recommendations

    def add_learning_record(self, user_id: str, interaction_data: Dict[str, Any],
                           metadata: Dict[str, Any] = None):
        """
        添加学习记录

        Args:
            user_id: 用户ID
            interaction_data: 交互数据
            metadata: 元数据
        """
        learning_record = LearningRecord(
            user_id=user_id,
            interaction_id=interaction_data.get('interaction_id', ''),
            query_type=interaction_data.get('query_type', 'unknown'),
            query_content=interaction_data.get('query_content', ''),
            response_type=interaction_data.get('response_type', 'unknown'),
            response_content=interaction_data.get('response_content', ''),
            success=interaction_data.get('success', True),
            satisfaction=interaction_data.get('satisfaction', 4.0),
            timestamp=datetime.now(),
            learning_points=interaction_data.get('learning_points', []),
            feedback=interaction_data.get('feedback', ''),
            metadata=metadata or {}
        )

        self.learning_records.append(learning_record)

        # 限制学习记录数量
        if len(self.learning_records) > self.max_learning_records:
            self.learning_records = self.learning_records[-self.max_learning_records:]

        # 更新用户画像
        self.update_profile(user_id, interaction_data)

        # 检测模式
        self._detect_patterns(user_id, learning_record)

        # 保存到存储
        self._save_to_storage()

    def _detect_patterns(self, user_id: str, record: LearningRecord):
        """
        检测行为模式

        Args:
            user_id: 用户ID
            record: 学习记录
        """
        # 查询模式
        query_patterns = self._analyze_query_patterns(user_id, record)
        for pattern in query_patterns:
            self._add_behavior_pattern(user_id, 'query', pattern)

        # 响应模式
        response_patterns = self._analyze_response_patterns(user_id, record)
        for pattern in response_patterns:
            self._add_behavior_pattern(user_id, 'response', pattern)

    def _analyze_query_patterns(self, user_id: str, record: LearningRecord) -> List[Dict[str, Any]]:
        """分析查询模式"""
        patterns = []

        # 关键词模式
        keywords = self._extract_keywords(record.query_content)
        if keywords:
            patterns.append({
                'type': 'keywords',
                'data': keywords,
                'confidence': 0.8
            })

        # 查询长度模式
        query_length = len(record.query_content.split())
        if query_length > 50:
            patterns.append({
                'type': 'long_query',
                'data': {'length': query_length},
                'confidence': 0.9
            })

        # 时间模式
        hour = record.timestamp.hour
        if 9 <= hour <= 11 or 14 <= hour <= 16:
            patterns.append({
                'type': 'peak_time',
                'data': {'hour': hour},
                'confidence': 0.7
            })

        return patterns

    def _analyze_response_patterns(self, user_id: str, record: LearningRecord) -> List[Dict[str, Any]]:
        """分析响应模式"""
        patterns = []

        # 满意度模式
        if record.satisfaction >= 4.5:
            patterns.append({
                'type': 'high_satisfaction',
                'data': {'satisfaction': record.satisfaction},
                'confidence': 0.8
            })
        elif record.satisfaction <= 2.0:
            patterns.append({
                'type': 'low_satisfaction',
                'data': {'satisfaction': record.satisfaction},
                'confidence': 0.8
            })

        # 响应长度模式
        response_length = len(record.response_content.split())
        if response_length > 200:
            patterns.append({
                'type': 'detailed_response',
                'data': {'length': response_length},
                'confidence': 0.9
            })
        elif response_length < 50:
            patterns.append({
                'type': 'brief_response',
                'data': {'length': response_length},
                'confidence': 0.9
            })

        return patterns

    def _add_behavior_pattern(self, user_id: str, pattern_type: str,
                             pattern_data: Dict[str, Any]):
        """
        添加行为模式

        Args:
            user_id: 用户ID
            pattern_type: 模式类型
            pattern_data: 模式数据
        """
        pattern_id = f"{pattern_type}_{datetime.now().timestamp()}"

        # 检查是否已有类似模式
        existing_patterns = self.behavior_patterns.get(user_id, [])
        for pattern in existing_patterns:
            if pattern.pattern_type == pattern_type and self._similar_patterns(pattern.pattern_data, pattern_data):
                # 更新现有模式
                pattern.usage_count += 1
                pattern.last_updated = datetime.now()
                if pattern.success_rate < 1.0:
                    pattern.success_rate = min(1.0, pattern.success_rate + 0.1)
                return

        # 创建新模式
        new_pattern = BehaviorPattern(
            user_id=user_id,
            pattern_type=pattern_type,
            pattern_id=pattern_id,
            pattern_data=pattern_data,
            confidence=self.pattern_detection_threshold,
            usage_count=1,
            success_rate=1.0
        )

        self.behavior_patterns[user_id].append(new_pattern)

        # 限制模式数量
        if len(self.behavior_patterns[user_id]) > 100:
            # 移除置信度最低的模式
            self.behavior_patterns[user_id].sort(key=lambda x: x.confidence)
            self.behavior_patterns[user_id] = self.behavior_patterns[user_id][-100:]

    def _similar_patterns(self, pattern1: Dict[str, Any], pattern2: Dict[str, Any]) -> bool:
        """
        判断两个模式是否相似

        Args:
            pattern1: 模式1
            pattern2: 模式2

        Returns:
            bool: 是否相似
        """
        # 简单的相似度检查
        if pattern1['type'] != pattern2['type']:
            return False

        # 对于关键词模式
        if pattern1['type'] == 'keywords':
            intersection = set(pattern1['data']) & set(pattern2['data'])
            union = set(pattern1['data']) | set(pattern2['data'])
            similarity = len(intersection) / len(union) if union else 0
            return similarity > 0.5

        # 对于数值模式
        if 'length' in pattern1 and 'length' in pattern2:
            diff = abs(pattern1['length'] - pattern2['length'])
            return diff < pattern1['length'] * 0.3

        return False

    def get_user_clusters(self, n_clusters: int = 5) -> Dict[str, Any]:
        """
        获取用户聚类

        Args:
            n_clusters: 聚类数量

        Returns:
            Dict[str, Any]: 聚类结果
        """
        if not self.user_profiles:
            return {'error': '没有用户数据'}

        # 准备特征数据
        feature_data = []
        for profile in self.user_profiles.values():
            features = [
                profile.interaction_count,
                profile.average_confidence,
                len(profile.preferred_domains),
                1 if profile.learning_style == 'visual' else 0,
                1 if profile.learning_style == 'auditory' else 0,
                1 if profile.learning_style == 'kinesthetic' else 0,
                1 if profile.complexity_tolerance == 'high' else 0
            ]
            feature_data.append(features)

        # 标准化数据
        scaler = StandardScaler()
        scaled_data = scaler.fit_transform(feature_data)

        # 聚类
        kmeans = KMeans(n_clusters=n_clusters, n_init=self.clustering_n_init, random_state=42)
        clusters = kmeans.fit_predict(scaled_data)

        # 组织结果
        result = {
            'n_clusters': n_clusters,
            'cluster_centers': kmeans.cluster_centers_.tolist(),
            'cluster_assignments': {},
            'cluster_stats': {}
        }

        # 分配用户到聚类
        for i, (user_id, profile) in enumerate(self.user_profiles.items()):
            cluster_id = clusters[i]
            result['cluster_assignments'][user_id] = int(cluster_id)

        # 计算聚类统计
        for cluster_id in range(n_clusters):
            cluster_users = [
                profile for i, profile in enumerate(self.user_profiles.values())
                if clusters[i] == cluster_id
            ]

            if cluster_users:
                result['cluster_stats'][cluster_id] = {
                    'user_count': len(cluster_users),
                    'avg_interactions': np.mean([u.interaction_count for u in cluster_users]),
                    'avg_confidence': np.mean([u.average_confidence for u in cluster_users]),
                    'common_domains': self._get_common_domains(cluster_users),
                    'common_learning_style': self._get_common_learning_style(cluster_users)
                }

        return result

    def _get_common_domains(self, users: List[UserProfile]) -> List[str]:
        """获取共同领域"""
        domain_counts = defaultdict(int)
        for user in users:
            for domain in user.preferred_domains:
                domain_counts[domain] += 1

        # 返回出现频率最高的前3个领域
        return sorted(domain_counts.items(), key=lambda x: x[1], reverse=True)[:3]

    def _get_common_learning_style(self, users: List[UserProfile]) -> str:
        """获取共同学习风格"""
        style_counts = defaultdict(int)
        for user in users:
            style_counts[user.learning_style] += 1

        return max(style_counts.items(), key=lambda x: x[1])[0]

    def personalize_response(self, user_id: str, response: str,
                           response_type: str = 'text') -> str:
        """
        个性化响应

        Args:
            user_id: 用户ID
            response: 原始响应
            response_type: 响应类型

        Returns:
            str: 个性化响应
        """
        if user_id not in self.user_profiles:
            return response

        profile = self.user_profiles[user_id]

        # 根据通信偏好调整
        if profile.communication_preference == 'simple':
            # 简化响应
            response = self._simplify_response(response)
        elif profile.communication_preference == 'structured':
            # 结构化响应
            response = self._structure_response(response)

        # 根据学习风格调整
        if profile.learning_style == 'visual' and response_type == 'text':
            # 添加可视化提示
            response = self._add_visual_elements(response)

        return response

    def _simplify_response(self, response: str) -> str:
        """简化响应内容"""
        # 移除复杂的术语
        complex_terms = ['架构', '实现', '优化', '集成']
        for term in complex_terms:
            response = response.replace(term, '处理')

        # 确保段落简短
        sentences = response.split('。')
        simplified = []
        for sentence in sentences:
            if len(sentence) > 100:
                simplified.append(sentence[:100] + '...')
            else:
                simplified.append(sentence)

        return '。'.join(simplified)

    def _structure_response(self, response: str) -> str:
        """结构化响应内容"""
        # 添加标题和列表
        if '建议' in response:
            response = response.replace('建议：', '\n### 建议\n')
            response = response.replace('。', '\n• ') + '\n'

        return response

    def _add_visual_elements(self, response: str) -> str:
        """添加视觉元素"""
        # 可以在这里添加图表提示、格式化等
        return response + '\n\n（提示：建议配合图表查看以获得更好效果）'

    def _save_to_storage(self):
        """保存到存储"""
        if self.storage_backend == 'file':
            data = {
                'user_profiles': {
                    uid: {
                        'user_id': up.user_id,
                        'username': up.username,
                        'created_at': up.created_at.isoformat(),
                        'last_interaction': up.last_interaction.isoformat(),
                        'interaction_count': up.interaction_count,
                        'total_processing_time': up.total_processing_time,
                        'average_confidence': up.average_confidence,
                        'preferred_domains': up.preferred_domains,
                        'learning_style': up.learning_style,
                        'complexity_tolerance': up.complexity_tolerance,
                        'communication_preference': up.communication_preference,
                        'usage_patterns': up.usage_patterns,
                        'metadata': up.metadata
                    }
                    for uid, up in self.user_profiles.items()
                },
                'learning_records': [
                    {
                        'user_id': lr.user_id,
                        'interaction_id': lr.interaction_id,
                        'query_type': lr.query_type,
                        'query_content': lr.query_content,
                        'response_type': lr.response_type,
                        'response_content': lr.response_content,
                        'success': lr.success,
                        'satisfaction': lr.satisfaction,
                        'timestamp': lr.timestamp.isoformat(),
                        'learning_points': lr.learning_points,
                        'feedback': lr.feedback,
                        'metadata': lr.metadata
                    }
                    for lr in self.learning_records
                ]
            }

            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

    def _load_from_file(self):
        """从文件加载数据"""
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 加载用户画像
            for uid, up_data in data.get('user_profiles', {}).items():
                self.user_profiles[uid] = UserProfile(
                    user_id=up_data['user_id'],
                    username=up_data.get('username'),
                    created_at=datetime.fromisoformat(up_data['created_at']),
                    last_interaction=datetime.fromisoformat(up_data['last_interaction']),
                    interaction_count=up_data['interaction_count'],
                    total_processing_time=up_data['total_processing_time'],
                    average_confidence=up_data['average_confidence'],
                    preferred_domains=up_data.get('preferred_domains', []),
                    learning_style=up_data.get('learning_style', 'balanced'),
                    complexity_tolerance=up_data.get('complexity_tolerance', 'medium'),
                    communication_preference=up_data.get('communication_preference', 'detailed'),
                    usage_patterns=up_data.get('usage_patterns', {}),
                    metadata=up_data.get('metadata', {})
                )

            # 加载学习记录
            for lr_data in data.get('learning_records', []):
                self.learning_records.append(LearningRecord(
                    user_id=lr_data['user_id'],
                    interaction_id=lr_data['interaction_id'],
                    query_type=lr_data['query_type'],
                    query_content=lr_data['query_content'],
                    response_type=lr_data['response_type'],
                    response_content=lr_data['response_content'],
                    success=lr_data['success'],
                    satisfaction=lr_data['satisfaction'],
                    timestamp=datetime.fromisoformat(lr_data['timestamp']),
                    learning_points=lr_data.get('learning_points', []),
                    feedback=lr_data.get('feedback', ''),
                    metadata=lr_data.get('metadata', {})
                ))

        except FileNotFoundError:
            pass
        except Exception as e:
            self.logger.error(f"加载数据失败: {str(e)}")

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'total_users': len(self.user_profiles),
            'total_learning_records': len(self.learning_records),
            'total_behavior_patterns': sum(len(patterns) for patterns in self.behavior_patterns.values()),
            'storage_backend': self.storage_backend,
            'cache_size': {
                'user_profiles': len(self.user_profiles),
                'learning_records': len(self.learning_records),
                'behavior_patterns': sum(len(patterns) for patterns in self.behavior_patterns.values())
            }
        }