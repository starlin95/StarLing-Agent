"""
会话记忆
管理当前会话的交互历史、上下文和临时变量
"""

import json
import time
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, field

try:
    import redis
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

import pickle


@dataclass
class Interaction:
    """交互记录"""
    session_id: str  # 会话ID
    user_id: str  # 用户ID
    query: str  # 用户查询
    response: str  # 助手响应
    timestamp: datetime  # 时间戳
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据
    confidence: float = 1.0  # 响应置信度
    processing_time: float = 0.0  # 处理时间（秒）


@dataclass
class Context:
    """上下文信息"""
    session_id: str  # 会话ID
    current_intent: Optional[str] = None  # 当前意图
    entities: Dict[str, Any] = field(default_factory=dict)  # 当前实体
    history: List[Dict[str, Any]] = field(default_factory=list)  # 历史上下文
    variables: Dict[str, Any] = field(default_factory=dict)  # 临时变量
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


class SessionMemory:
    """
    会话记忆管理
    负责管理单个会话的历史记录、上下文和临时变量
    """

    def __init__(self, session_id: str, config: Dict[str, Any] = None):
        """
        初始化会话记忆

        Args:
            session_id: 会话ID
            config: 配置字典
        """
        self.session_id = session_id
        self.config = config or {}
        self.logger = self._get_logger()

        # 内存存储
        self.interactions: List[Interaction] = []
        self.context: Context = Context(session_id=session_id)
        self.variables: Dict[str, Any] = {}

        # Redis客户端（用于持久化）
        self.redis_client = None
        if self.config.get('redis', {}).get('enabled', False):
            self.redis_client = redis.Redis(
                host=self.config['redis'].get('host', 'localhost'),
                port=self.config['redis'].get('port', 6379),
                password=self.config['redis'].get('password'),
                decode_responses=True
            )

        # 最大交互记录数
        self.max_interactions = self.config.get('max_interactions', 100)

    def _get_logger(self):
        """获取日志记录器"""
        import logging
        return logging.getLogger(__name__)

    def add_interaction(self, user_query: str, agent_response: str,
                       confidence: float = 1.0, processing_time: float = 0.0,
                       metadata: Dict[str, Any] = None):
        """
        添加交互记录

        Args:
            user_query: 用户查询
            agent_response: 助手响应
            confidence: 响应置信度
            processing_time: 处理时间
            metadata: 额外元数据
        """
        interaction = Interaction(
            session_id=self.session_id,
            user_id=self.context.metadata.get('user_id', 'unknown'),
            query=user_query,
            response=agent_response,
            timestamp=datetime.now(),
            confidence=confidence,
            processing_time=processing_time,
            metadata=metadata or {}
        )

        # 添加到交互列表
        self.interactions.append(interaction)

        # 限制交互记录数量
        if len(self.interactions) > self.max_interactions:
            self.interactions = self.interactions[-self.max_interactions:]

        # 更新上下文
        self._update_context(interaction)

        # 持久化到Redis
        self._persist_to_redis()

        self.logger.debug(f"添加交互记录: {user_query[:50]}...")

    def _update_context(self, interaction: Interaction):
        """
        更新上下文信息

        Args:
            interaction: 新的交互记录
        """
        # 更新历史上下文
        self.context.history.append({
            'query': interaction.query,
            'response': interaction.response,
            'timestamp': interaction.timestamp.isoformat(),
            'confidence': interaction.confidence,
            'metadata': interaction.metadata
        })

        # 限制历史上下文数量
        if len(self.context.history) > 10:
            self.context.history = self.context.history[-10:]

    def get_context(self) -> Dict[str, Any]:
        """
        获取当前上下文

        Returns:
            Dict[str, Any]: 上下文信息
        """
        # 提取最近的交互
        recent_interactions = [
            {
                'query': h['query'],
                'response': h['response'],
                'timestamp': h['timestamp']
            }
            for h in self.context.history[-5:]  # 最近5次交互
        ]

        # 提取实体信息
        entities = self.context.entities.copy()

        # 获取用户画像信息（如果存在）
        user_profile = self.variables.get('user_profile', {})

        return {
            'session_id': self.session_id,
            'current_intent': self.context.current_intent,
            'entities': entities,
            'recent_interactions': recent_interactions,
            'user_profile': user_profile,
            'variables': self.variables.copy()
        }

    def get_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        获取交互历史

        Args:
            limit: 返回记录数

        Returns:
            List[Dict[str, Any]]: 交互历史
        """
        return [
            {
                'query': interaction.query,
                'response': interaction.response,
                'timestamp': interaction.timestamp.isoformat(),
                'confidence': interaction.confidence,
                'processing_time': interaction.processing_time,
                'metadata': interaction.metadata
            }
            for interaction in self.interactions[-limit:]
        ]

    def set_variable(self, key: str, value: Any):
        """
        设置临时变量

        Args:
            key: 变量名
            value: 变量值
        """
        self.variables[key] = value
        self._persist_to_redis()

    def get_variable(self, key: str, default: Any = None) -> Any:
        """
        获取临时变量

        Args:
            key: 变量名
            default: 默认值

        Returns:
            Any: 变量值
        """
        return self.variables.get(key, default)

    def set_intent(self, intent: str):
        """
        设置当前意图

        Args:
            intent: 意图类型
        """
        self.context.current_intent = intent
        self._persist_to_redis()

    def get_intent(self) -> Optional[str]:
        """
        获取当前意图

        Args:
            return: 当前意图
        """
        return self.context.current_intent

    def add_entity(self, key: str, value: Any):
        """
        添加实体信息

        Args:
            key: 实体名
            value: 实体值
        """
        self.context.entities[key] = value
        self._persist_to_redis()

    def get_entity(self, key: str, default: Any = None) -> Any:
        """
        获取实体信息

        Args:
            key: 实体名
            default: 默认值

        Returns:
            Any: 实体值
        """
        return self.context.entities.get(key, default)

    def get_statistics(self) -> Dict[str, Any]:
        """
        获取会话统计信息

        Returns:
            Dict[str, Any]: 统计信息
        """
        if not self.interactions:
            return {
                'total_interactions': 0,
                'average_confidence': 0.0,
                'total_processing_time': 0.0,
                'session_duration': 0
            }

        total_time = sum(i.processing_time for i in self.interactions)
        avg_confidence = sum(i.confidence for i in self.interactions) / len(self.interactions)

        # 计算会话持续时间
        start_time = self.interactions[0].timestamp
        end_time = self.interactions[-1].timestamp
        duration = (end_time - start_time).total_seconds()

        return {
            'total_interactions': len(self.interactions),
            'average_confidence': avg_confidence,
            'total_processing_time': total_time,
            'average_processing_time': total_time / len(self.interactions),
            'session_duration': duration,
            'first_interaction': start_time.isoformat(),
            'last_interaction': end_time.isoformat()
        }

    def clear(self):
        """清空会话记忆"""
        self.interactions.clear()
        self.context = Context(session_id=self.session_id)
        self.variables.clear()
        self._persist_to_redis()
        self.logger.info(f"清空会话记忆: {self.session_id}")

    def _persist_to_redis(self):
        """
        持久化到Redis
        """
        if not self.redis_client:
            return

        try:
            # 序列化数据
            data = {
                'interactions': [
                    {
                        'session_id': i.session_id,
                        'user_id': i.user_id,
                        'query': i.query,
                        'response': i.response,
                        'timestamp': i.timestamp.isoformat(),
                        'metadata': i.metadata,
                        'confidence': i.confidence,
                        'processing_time': i.processing_time
                    }
                    for i in self.interactions
                ],
                'context': {
                    'session_id': self.context.session_id,
                    'current_intent': self.context.current_intent,
                    'entities': self.context.entities,
                    'history': self.context.history,
                    'variables': self.context.variables,
                    'metadata': self.context.metadata
                },
                'variables': self.variables
            }

            # 存储到Redis
            key = f"session_memory:{self.session_id}"
            self.redis_client.setex(
                key,
                self.config.get('redis_ttl', 3600),  # 默认1小时过期
                json.dumps(data)
            )

        except Exception as e:
            self.logger.error(f"持久化到Redis失败: {str(e)}")

    @classmethod
    def load_from_redis(cls, session_id: str, config: Dict[str, Any] = None):
        """
        从Redis加载会话记忆

        Args:
            session_id: 会话ID
            config: 配置字典

        Returns:
            SessionMemory: 会话记忆实例
        """
        redis_client = None
        if config and config.get('redis', {}).get('enabled', False):
            redis_client = redis.Redis(
                host=config['redis'].get('host', 'localhost'),
                port=config['redis'].get('port', 6379),
                password=config['redis'].get('password'),
                decode_responses=True
            )

        if not redis_client:
            return cls(session_id, config)

        try:
            key = f"session_memory:{session_id}"
            data_str = redis_client.get(key)
            if data_str:
                data = json.loads(data_str)

                # 创建实例
                session_memory = cls(session_id, config)

                # 恢复交互记录
                session_memory.interactions = [
                    Interaction(
                        session_id=i['session_id'],
                        user_id=i['user_id'],
                        query=i['query'],
                        response=i['response'],
                        timestamp=datetime.fromisoformat(i['timestamp']),
                        metadata=i['metadata'],
                        confidence=i['confidence'],
                        processing_time=i['processing_time']
                    )
                    for i in data['interactions']
                ]

                # 恢复上下文
                context_data = data['context']
                session_memory.context = Context(
                    session_id=context_data['session_id'],
                    current_intent=context_data['current_intent'],
                    entities=context_data['entities'],
                    history=context_data['history'],
                    variables=context_data['variables'],
                    metadata=context_data['metadata']
                )

                # 恢复变量
                session_memory.variables = data['variables']

                return session_memory

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.error(f"从Redis加载会话记忆失败: {str(e)}")

        # 如果加载失败，创建新实例
        return cls(session_id, config)

    def export_to_json(self) -> str:
        """
        导出会话记忆为JSON格式

        Returns:
            str: JSON字符串
        """
        data = {
            'session_id': self.session_id,
            'exported_at': datetime.now().isoformat(),
            'statistics': self.get_statistics(),
            'interactions': [
                {
                    'query': interaction.query,
                    'response': interaction.response,
                    'timestamp': interaction.timestamp.isoformat(),
                    'confidence': interaction.confidence,
                    'processing_time': interaction.processing_time,
                    'metadata': interaction.metadata
                }
                for interaction in self.interactions
            ],
            'context': {
                'current_intent': self.context.current_intent,
                'entities': self.context.entities,
                'variables': self.variables
            }
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    def search_interactions(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        搜索历史交互

        Args:
            query: 搜索关键词
            limit: 返回数量限制

        Returns:
            List[Dict[str, Any]]: 匹配的交互记录
        """
        query_lower = query.lower()
        matches = []

        for interaction in reversed(self.interactions):
            if (query_lower in interaction.query.lower() or
                query_lower in interaction.response.lower()):
                matches.append({
                    'query': interaction.query,
                    'response': interaction.response,
                    'timestamp': interaction.timestamp.isoformat(),
                    'confidence': interaction.confidence
                })
                if len(matches) >= limit:
                    break

        return matches