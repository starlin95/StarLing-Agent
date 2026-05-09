"""
知识更新器
动态更新知识库，支持领域知识更新、趋势学习和模式识别
"""

import json
from typing import Dict, List, Any, Optional, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict
import logging

try:
    import numpy as np
except ImportError:
    np = None
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
except ImportError:
    TfidfVectorizer = None
try:
    from sklearn.cluster import KMeans
except ImportError:
    KMeans = None
try:
    from sklearn.metrics.pairwise import cosine_similarity
except ImportError:
    cosine_similarity = None


@dataclass
class KnowledgeUpdate:
    """知识更新"""
    update_id: str  # 更新ID
    knowledge_type: str  # 知识类型：fact, pattern, relationship
    topic: str  # 主题
    content: str  # 内容
    confidence: float  # 置信度 0-1
    importance: float  # 重要性 0-1
    sources: List[str] = field(default_factory=list)  # 来源
    created_at: datetime = field(default_factory=datetime.now)  # 创建时间
    validated: bool = False  # 是否已验证
    validation_count: int = 0  # 验证次数
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class Trend:
    """趋势"""
    trend_id: str  # 趋势ID
    category: str  # 类别：tech, marketing, general
    topic: str  # 主题
    direction: str  # 方向：increasing, decreasing, stable, emerging
    strength: float  # 强度 0-1
    confidence: float  # 置信度 0-1
    detected_at: datetime = field(default_factory=datetime.now)  # 检测时间
    supporting_evidence: List[Dict[str, Any]] = field(default_factory=list)  # 支持证据
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class Pattern:
    """模式"""
    pattern_id: str  # 模式ID
    pattern_type: str  # 模式类型：temporal, structural, semantic
    description: str  # 描述
    frequency: int  # 频次
    confidence: float  # 置信度 0-1
    first_observed: datetime  # 首次观察到的时间
    last_observed: datetime = field(default_factory=datetime.now)  # 最后观察到的时间
    examples: List[str] = field(default_factory=list)  # 示例
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


class KnowledgeUpdater:
    """
    知识更新器
    管理知识库的动态更新，支持趋势学习和模式识别
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化知识更新器

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # 存储后端
        self.storage_backend = config.get('storage_backend', 'memory')
        self.data_file = config.get('data_file', 'knowledge_updates.json')

        # 存储结构
        self.updates: List[KnowledgeUpdate] = []
        self.trends: Dict[str, Trend] = {}
        self.patterns: Dict[str, Pattern] = {}

        # 知识图谱连接（如果配置了）
        self.knowledge_graph = None

        # 更新参数
        self.update_threshold = config.get('update_threshold', 3)  # 至少3次确认
        self.trend_detection_window = config.get('trend_detection_window', 30)  # 30天
        self.min_pattern_frequency = config.get('min_pattern_frequency', 5)  # 最小频次

        # 向量化器（用于文本相似度）
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')

        # 加载历史数据
        self._load_data()

    def add_knowledge_update(self, knowledge_type: str, topic: str,
                          content: str, confidence: float = 1.0,
                          importance: float = 0.5, sources: List[str] = None,
                          metadata: Dict[str, Any] = None):
        """
        添加知识更新

        Args:
            knowledge_type: 知识类型
            topic: 主题
            content: 内容
            confidence: 置信度
            importance: 重要性
            sources: 来源
            metadata: 元数据
        """
        # 检查是否已有相似更新
        similar_update = self._find_similar_update(topic, content)
        if similar_update:
            # 增加验证次数
            similar_update.validation_count += 1
            # 更新置信度（使用加权平均）
            similar_update.confidence = (
                similar_update.confidence * similar_update.validation_count + confidence
            ) / (similar_update.validation_count + 1)
            # 如果验证次数足够，标记为已验证
            if similar_update.validation_count >= self.update_threshold:
                similar_update.validated = True

            self.logger.info(f"更新现有知识: {topic} (验证次数: {similar_update.validation_count})")
            return similar_update

        # 创建新更新
        update = KnowledgeUpdate(
            update_id=f"ku_{datetime.now().timestamp()}",
            knowledge_type=knowledge_type,
            topic=topic,
            content=content,
            confidence=confidence,
            importance=importance,
            sources=sources or [],
            metadata=metadata or {}
        )

        self.updates.append(update)
        self._save_data()

        # 检测新模式
        self._detect_patterns(update)

        self.logger.info(f"添加知识更新: {topic} (类型: {knowledge_type})")

        return update

    def _find_similar_update(self, topic: str, content: str) -> Optional[KnowledgeUpdate]:
        """
        查找相似的知识更新

        Args:
            topic: 主题
            content: 内容

        Returns:
            Optional[KnowledgeUpdate]: 相似的更新
        """
        # 查找相同主题的未验证更新
        for update in self.updates:
            if (update.topic == topic and
                not update.validated and
                update.validation_count < self.update_threshold):
                # 检查内容相似度
                similarity = self._calculate_content_similarity(update.content, content)
                if similarity > 0.7:  # 相似度阈值
                    return update

        return None

    def _calculate_content_similarity(self, content1: str, content2: str) -> float:
        """
        计算内容相似度

        Args:
            content1: 内容1
            content2: 内容2

        Returns:
            float: 相似度 0-1
        """
        try:
            # 向量化内容
            tfidf_matrix = self.vectorizer.fit_transform([content1, content2])
            # 计算余弦相似度
            similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            return float(similarity)
        except:
            return 0.0

    def _detect_patterns(self, update: KnowledgeUpdate):
        """
        检测新模式

        Args:
            update: 知识更新
        """
        # 时间模式
        self._detect_temporal_patterns(update)

        # 结构模式
        self._detect_structural_patterns(update)

        # 语义模式
        self._detect_semantic_patterns(update)

    def _detect_temporal_patterns(self, update: KnowledgeUpdate):
        """
        检测时间模式

        Args:
            update: 知识更新
        """
        # 获取同一主题的最近更新
        same_topic_updates = [
            u for u in self.updates
            if u.topic == update.topic and
               (datetime.now() - u.created_at).days <= self.trend_detection_window
        ]

        if len(same_topic_updates) >= self.min_pattern_frequency:
            # 检测更新频率趋势
            time_diffs = []
            for i in range(1, len(same_topic_updates)):
                diff = (same_topic_updates[i].created_at -
                        same_topic_updates[i-1].created_at).days
                time_diffs.append(diff)

            avg_diff = np.mean(time_diffs) if time_diffs else 0

            # 创建或更新模式
            pattern_id = f"temporal_{update.topic.replace(' ', '_')}"
            if pattern_id not in self.patterns:
                self.patterns[pattern_id] = Pattern(
                    pattern_id=pattern_id,
                    pattern_type='temporal',
                    description=f"{update.topic}主题的知识更新频率约为{avg_diff:.1f}天",
                    frequency=len(same_topic_updates),
                    confidence=min(1.0, len(same_topic_updates) / self.min_pattern_frequency),
                    first_observed=same_topic_updates[0].created_at,
                    examples=[u.content for u in same_topic_updates[-5:]]
                )
            else:
                pattern = self.patterns[pattern_id]
                pattern.frequency = len(same_topic_updates)
                pattern.last_observed = datetime.now()
                pattern.confidence = min(1.0, pattern.frequency / self.min_pattern_frequency)

    def _detect_structural_patterns(self, update: KnowledgeUpdate):
        """
        检测结构模式

        Args:
            update: 知识更新
        """
        # 分析内容结构
        content = update.content.lower()

        # 检测问题-答案模式
        if '问题' in content and '答案' in content:
            pattern_id = f"structural_qa_{update.topic.replace(' ', '_')}"
            if pattern_id not in self.patterns:
                self.patterns[pattern_id] = Pattern(
                    pattern_id=pattern_id,
                    pattern_type='structural',
                    description=f"{update.topic}主题具有问题-答案结构",
                    frequency=1,
                    confidence=0.5,
                    first_observed=datetime.now(),
                    examples=[update.content]
                )
            else:
                pattern = self.patterns[pattern_id]
                pattern.frequency += 1
                pattern.last_observed = datetime.now()
                pattern.confidence = min(1.0, pattern.frequency / self.min_pattern_frequency)

    def _detect_semantic_patterns(self, update: KnowledgeUpdate):
        """
        检测语义模式

        Args:
            update: 知识更新
        """
        # 对最近的知识更新进行聚类
        recent_updates = [
            u for u in self.updates
            if (datetime.now() - u.created_at).days <= self.trend_detection_window
        ]

        if len(recent_updates) >= self.min_pattern_frequency:
            try:
                # 提取特征（主题词）
                topics = [u.topic for u in recent_updates]

                # 使用TF-IDF向量化和K-means聚类
                vectorizer = TfidfVectorizer(max_features=10)
                tfidf_matrix = vectorizer.fit_transform(topics)

                # 确定聚类数量
                n_clusters = min(3, len(recent_updates) // self.min_pattern_frequency)

                if n_clusters >= 2:
                    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
                    clusters = kmeans.fit_predict(tfidf_matrix)

                    # 分析聚类结果
                    for cluster_id in range(n_clusters):
                        cluster_updates = [
                            u for i, u in enumerate(recent_updates)
                            if clusters[i] == cluster_id
                        ]

                        if len(cluster_updates) >= self.min_pattern_frequency:
                            # 提取共同特征
                            common_words = self._extract_common_words(
                                [u.topic for u in cluster_updates]
                            )

                            pattern_id = f"semantic_cluster_{cluster_id}"
                            self.patterns[pattern_id] = Pattern(
                                pattern_id=pattern_id,
                                pattern_type='semantic',
                                description=f"主题簇: {', '.join(common_words)}",
                                frequency=len(cluster_updates),
                                confidence=0.6,
                                first_observed=cluster_updates[0].created_at,
                                examples=[u.topic for u in cluster_updates[-5:]]
                            )
            except Exception as e:
                self.logger.error(f"语义模式检测失败: {str(e)}")

    def _extract_common_words(self, texts: List[str]) -> List[str]:
        """
        提取共同词汇

        Args:
            texts: 文本列表

        Returns:
            List[str]: 共同词汇
        """
        # 简单的词频统计
        word_counts = defaultdict(int)
        for text in texts:
            words = text.lower().split()
            for word in words:
                if len(word) > 2:  # 过滤短词
                    word_counts[word] += 1

        # 返回出现频率最高的词
        sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
        return [word for word, count in sorted_words[:5]]

    def detect_trends(self) -> List[Trend]:
        """
        检测趋势

        Returns:
            List[Trend]: 趋势列表
        """
        trends = []
        cutoff_time = datetime.now() - timedelta(days=self.trend_detection_window)

        # 按类别分组更新
        category_updates = defaultdict(list)
        for update in self.updates:
            if update.created_at > cutoff_time:
                category_updates[update.metadata.get('category', 'general')].append(update)

        # 检测每个类别的趋势
        for category, updates in category_updates.items():
            if len(updates) < self.min_pattern_frequency:
                continue

            # 按主题统计
            topic_counts = defaultdict(int)
            for update in updates:
                topic_counts[update.topic] += 1

            # 找出热门主题（上升趋势）
            avg_count = np.mean(list(topic_counts.values()))
            emerging_topics = [
                (topic, count)
                for topic, count in topic_counts.items()
                if count > avg_count * 1.5  # 超过平均数1.5倍
            ]

            for topic, count in emerging_topics:
                trend_id = f"trend_{category}_{topic.replace(' ', '_')}"
                trend = Trend(
                    trend_id=trend_id,
                    category=category,
                    topic=topic,
                    direction='emerging',
                    strength=min(1.0, count / avg_count - 1),
                    confidence=0.7,
                    supporting_evidence=[
                        {
                            'update_id': u.update_id,
                            'created_at': u.created_at.isoformat(),
                            'confidence': u.confidence
                        }
                        for u in updates
                        if u.topic == topic
                    ]
                )
                self.trends[trend_id] = trend
                trends.append(trend)

        return trends

    def get_knowledge_updates(self, category: str = None,
                           validated_only: bool = False,
                           limit: int = 50) -> List[KnowledgeUpdate]:
        """
        获取知识更新

        Args:
            category: 类别过滤
            validated_only: 是否只返回已验证的更新
            limit: 返回数量限制

        Returns:
            List[KnowledgeUpdate]: 知识更新列表
        """
        results = [
            u for u in self.updates
            if (not validated_only or u.validated) and
               (not category or u.metadata.get('category') == category)
        ]

        # 按重要性和时间排序
        results.sort(key=lambda x: (x.importance, x.created_at), reverse=True)

        return results[:limit]

    def get_patterns(self, pattern_type: str = None,
                   min_frequency: int = None) -> List[Pattern]:
        """
        获取模式

        Args:
            pattern_type: 模式类型过滤
            min_frequency: 最小频次过滤

        Returns:
            List[Pattern]: 模式列表
        """
        results = [
            p for p in self.patterns.values()
            if (not pattern_type or p.pattern_type == pattern_type) and
               (not min_frequency or p.frequency >= min_frequency)
        ]

        # 按置信度和频次排序
        results.sort(key=lambda x: (x.confidence, x.frequency), reverse=True)

        return results

    def validate_updates(self, validation_data: List[Dict[str, Any]]) -> List[str]:
        """
        验证知识更新

        Args:
            validation_data: 验证数据

        Returns:
            List[str]: 验证通过的更新ID列表
        """
        validated_ids = []

        for data in validation_data:
            update_id = data.get('update_id')
            is_valid = data.get('valid', True)

            if update_id in self.updates:
                update = self.updates[update_id]
                update.validation_count += 1

                if is_valid:
                    update.confidence = min(1.0, update.confidence + 0.1)
                    if update.validation_count >= self.update_threshold:
                        update.validated = True
                        validated_ids.append(update_id)
                else:
                    update.confidence = max(0.1, update.confidence - 0.1)

        self._save_data()
        return validated_ids

    def export_knowledge(self) -> Dict[str, Any]:
        """
        导出知识

        Returns:
            Dict[str, Any]: 知识数据
        """
        return {
            'export_timestamp': datetime.now().isoformat(),
            'knowledge_updates': [
                {
                    'update_id': u.update_id,
                    'knowledge_type': u.knowledge_type,
                    'topic': u.topic,
                    'content': u.content,
                    'confidence': u.confidence,
                    'importance': u.importance,
                    'sources': u.sources,
                    'created_at': u.created_at.isoformat(),
                    'validated': u.validated,
                    'validation_count': u.validation_count,
                    'metadata': u.metadata
                }
                for u in self.updates
            ],
            'trends': [
                {
                    'trend_id': t.trend_id,
                    'category': t.category,
                    'topic': t.topic,
                    'direction': t.direction,
                    'strength': t.strength,
                    'confidence': t.confidence,
                    'detected_at': t.detected_at.isoformat(),
                    'supporting_evidence': t.supporting_evidence
                }
                for t in self.trends.values()
            ],
            'patterns': [
                {
                    'pattern_id': p.pattern_id,
                    'pattern_type': p.pattern_type,
                    'description': p.description,
                    'frequency': p.frequency,
                    'confidence': p.confidence,
                    'first_observed': p.first_observed.isoformat(),
                    'last_observed': p.last_observed.isoformat(),
                    'examples': p.examples
                }
                for p in self.patterns.values()
            ],
            'statistics': {
                'total_updates': len(self.updates),
                'total_trends': len(self.trends),
                'total_patterns': len(self.patterns),
                'validated_updates': sum(1 for u in self.updates if u.validated),
                'pending_validations': sum(1 for u in self.updates if not u.validated)
            }
        }

    def _save_data(self):
        """保存数据到文件"""
        if self.storage_backend == 'file':
            try:
                data = {
                    'updates': [
                        {
                            'update_id': u.update_id,
                            'knowledge_type': u.knowledge_type,
                            'topic': u.topic,
                            'content': u.content,
                            'confidence': u.confidence,
                            'importance': u.importance,
                            'sources': u.sources,
                            'created_at': u.created_at.isoformat(),
                            'validated': u.validated,
                            'validation_count': u.validation_count,
                            'metadata': u.metadata
                        }
                        for u in self.updates
                    ],
                    'trends': [
                        {
                            'trend_id': t.trend_id,
                            'category': t.category,
                            'topic': t.topic,
                            'direction': t.direction,
                            'strength': t.strength,
                            'confidence': t.confidence,
                            'detected_at': t.detected_at.isoformat(),
                            'supporting_evidence': t.supporting_evidence,
                            'metadata': t.metadata
                        }
                        for t in self.trends.values()
                    ],
                    'patterns': [
                        {
                            'pattern_id': p.pattern_id,
                            'pattern_type': p.pattern_type,
                            'description': p.description,
                            'frequency': p.frequency,
                            'confidence': p.confidence,
                            'first_observed': p.first_observed.isoformat(),
                            'last_observed': p.last_observed.isoformat(),
                            'examples': p.examples,
                            'metadata': p.metadata
                        }
                        for p in self.patterns.values()
                    ]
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

                # 加载更新
                for u_data in data.get('updates', []):
                    self.updates.append(KnowledgeUpdate(
                        update_id=u_data['update_id'],
                        knowledge_type=u_data['knowledge_type'],
                        topic=u_data['topic'],
                        content=u_data['content'],
                        confidence=u_data['confidence'],
                        importance=u_data['importance'],
                        sources=u_data['sources'],
                        created_at=datetime.fromisoformat(u_data['created_at']),
                        validated=u_data['validated'],
                        validation_count=u_data['validation_count'],
                        metadata=u_data.get('metadata', {})
                    ))

                # 加载趋势
                for t_data in data.get('trends', []):
                    self.trends[t_data['trend_id']] = Trend(
                        trend_id=t_data['trend_id'],
                        category=t_data['category'],
                        topic=t_data['topic'],
                        direction=t_data['direction'],
                        strength=t_data['strength'],
                        confidence=t_data['confidence'],
                        detected_at=datetime.fromisoformat(t_data['detected_at']),
                        supporting_evidence=t_data['supporting_evidence'],
                        metadata=t_data.get('metadata', {})
                    )

                # 加载模式
                for p_data in data.get('patterns', []):
                    self.patterns[p_data['pattern_id']] = Pattern(
                        pattern_id=p_data['pattern_id'],
                        pattern_type=p_data['pattern_type'],
                        description=p_data['description'],
                        frequency=p_data['frequency'],
                        confidence=p_data['confidence'],
                        first_observed=datetime.fromisoformat(p_data['first_observed']),
                        last_observed=datetime.fromisoformat(p_data['last_observed']),
                        examples=p_data['examples'],
                        metadata=p_data.get('metadata', {})
                    )

            except FileNotFoundError:
                pass
            except Exception as e:
                self.logger.error(f"加载数据失败: {str(e)}")