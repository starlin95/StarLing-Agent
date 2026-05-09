"""
全局记忆
管理长期知识、领域专家经验和成功案例库
"""

import json
from typing import Dict, List, Any, Optional, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, field

try:
    from neo4j import GraphDatabase
    HAS_NEO4J = True
except ImportError:
    HAS_NEO4J = False

import logging


@dataclass
class Memory:
    """记忆单元"""
    id: str  # 记忆ID
    key: str  # 记忆键
    content: Any  # 记忆内容
    type: str  # 记忆类型：knowledge, case, experience, pattern
    domain: str  # 领域：tech, marketing, general
    confidence: float  # 置信度 0-1
    importance: float  # 重要性 0-1
    access_count: int  # 访问次数
    last_accessed: datetime  # 最后访问时间
    created_at: datetime  # 创建时间
    updated_at: datetime  # 更新时间
    tags: List[str] = field(default_factory=list)  # 标签
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据
    embedding: Optional[List[float]] = None  # 向量嵌入（可选）


@dataclass
class Knowledge:
    """领域知识"""
    id: str  # 知识ID
    topic: str  # 知识主题
    content: str  # 知识内容
    domain: str  # 领域
    confidence: float  # 置信度
    sources: List[str] = field(default_factory=list)  # 知识来源
    related_topics: List[str] = field(default_factory=list)  # 相关主题
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


@dataclass
class Case:
    """成功案例"""
    id: str  # 案例ID
    title: str  # 案例标题
    problem: str  # 问题描述
    solution: str  # 解决方案
    outcome: str  # 结果
    domain: str  # 领域
    success_rate: float  # 成功率
    complexity: str  # 复杂度：low, medium, high
    lessons_learned: List[str] = field(default_factory=list)  # 经验教训
    tags: List[str] = field(default_factory=list)  # 标签
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据


class GlobalMemory:
    """
    全局记忆管理
    负责管理长期知识、领域专家经验和成功案例库
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化全局记忆

        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)

        # Neo4j驱动
        self.driver = None
        if config.get('global', {}).get('provider') == 'neo4j':
            neo4j_config = config['global']
            self.driver = GraphDatabase.driver(
                neo4j_config.get('uri', 'bolt://localhost:7687'),
                auth=(
                    neo4j_config.get('username', 'neo4j'),
                    neo4j_config.get('password', '')
                )
            )
            self._initialize_neo4j()

        # 知识库（内存缓存）
        self.knowledge_cache: Dict[str, Knowledge] = {}
        self.case_cache: Dict[str, Case] = {}
        self.memory_cache: Dict[str, Memory] = {}

        # 缓存大小限制
        self.max_cache_size = config.get('max_cache_size', 10000)

        # 向量嵌入模型（配置中指定）
        self.embedding_model = None
        if config.get('embedding_model'):
            # 这里可以集成嵌入模型
            pass

    def _initialize_neo4j(self):
        """初始化Neo4j数据库"""
        if not self.driver:
            return

        with self.driver.session() as session:
            # 创建索引
            session.run("CREATE INDEX IF NOT EXISTS FOR (m:Memory) ON (m.id)")
            session.run("CREATE INDEX IF NOT EXISTS FOR (m:Memory) ON (m.key)")
            session.run("CREATE INDEX IF NOT EXISTS FOR (k:Knowledge) ON (k.id)")
            session.run("CREATE INDEX IF NOT EXISTS FOR (c:Case) ON (c.id)")

            self.logger.info("Neo4j数据库初始化完成")

    def store(self, key: str, value: Any, tags: List[str] = None,
              domain: str = 'general', importance: float = 0.5,
              memory_type: str = 'knowledge', metadata: Dict[str, Any] = None):
        """
        存储记忆

        Args:
            key: 记忆键
            value: 记忆内容
            tags: 标签
            domain: 领域
            importance: 重要性
            memory_type: 记忆类型
            metadata: 元数据
        """
        memory_id = f"mem_{datetime.now().timestamp()}_{key}"

        memory = Memory(
            id=memory_id,
            key=key,
            content=value,
            type=memory_type,
            domain=domain,
            confidence=1.0,
            importance=importance,
            access_count=0,
            last_accessed=datetime.now(),
            created_at=datetime.now(),
            updated_at=datetime.now(),
            tags=tags or [],
            metadata=metadata or {}
        )

        # 添加到缓存
        self.memory_cache[memory_id] = memory

        # 限制缓存大小
        self._limit_cache_size()

        # 存储到Neo4j
        if self.driver:
            self._store_to_neo4j(memory)

        self.logger.debug(f"存储记忆: {key} (类型: {memory_type}, 领域: {domain})")

    def retrieve(self, query: str, domain: str = None,
                limit: int = 10, similarity_threshold: float = 0.7) -> List[Memory]:
        """
        检索相关记忆

        Args:
            query: 查询内容
            domain: 领域过滤
            limit: 返回数量
            similarity_threshold: 相似度阈值

        Returns:
            List[Memory]: 相关记忆列表
        """
        # 1. 先从缓存中搜索
        cached_results = self._search_cache(query, domain, limit)
        if cached_results:
            self._update_access_counts(cached_results)
            return cached_results[:limit]

        # 2. 从Neo4j搜索
        neo4j_results = []
        if self.driver:
            neo4j_results = self._search_neo4j(
                query, domain, limit, similarity_threshold
            )

        # 3. 合并结果
        all_results = cached_results + neo4j_results

        # 4. 更新访问计数
        self._update_access_counts(all_results)

        # 5. 缓存结果
        for memory in neo4j_results:
            if len(self.memory_cache) < self.max_cache_size:
                self.memory_cache[memory.id] = memory

        # 6. 返回最相关的结果
        all_results.sort(key=lambda x: (x.importance, x.access_count), reverse=True)

        return all_results[:limit]

    def _search_cache(self, query: str, domain: str = None,
                    limit: int = 10) -> List[Memory]:
        """
        在缓存中搜索记忆

        Args:
            query: 查询内容
            domain: 领域过滤
            limit: 返回数量

        Returns:
            List[Memory]: 相关记忆
        """
        query_lower = query.lower()
        results = []

        for memory in self.memory_cache.values():
            # 域过滤
            if domain and memory.domain != domain:
                continue

            # 精确匹配
            if query_lower in memory.key.lower():
                results.append(memory)
                continue

            # 标签匹配
            if any(query_lower in tag.lower() for tag in memory.tags):
                results.append(memory)
                continue

            # 内容匹配（如果是字符串）
            if isinstance(memory.content, str):
                if query_lower in memory.content.lower():
                    results.append(memory)

        return results[:limit]

    def _search_neo4j(self, query: str, domain: str = None,
                      limit: int = 10, threshold: float = 0.7) -> List[Memory]:
        """
        在Neo4j中搜索记忆

        Args:
            query: 查询内容
            domain: 领域过滤
            limit: 返回数量
            threshold: 相似度阈值

        Returns:
            List[Memory]: 相关记忆
        """
        if not self.driver:
            return []

        try:
            with self.driver.session() as session:
                # 构建Cypher查询
                cypher = """
                MATCH (m:Memory)
                WHERE m.key CONTAINS $query
                """
                params = {'query': query}

                if domain:
                    cypher += " AND m.domain = $domain"
                    params['domain'] = domain

                cypher += """
                WITH m, m.importance * (1 + log2(m.access_count + 1)) as score
                WHERE score >= $threshold
                RETURN m
                ORDER BY score DESC
                LIMIT $limit
                """
                params['threshold'] = threshold
                params['limit'] = limit

                result = session.run(cypher, params)

                memories = []
                for record in result:
                    node = record['m']
                    memory = Memory(
                        id=node['id'],
                        key=node['key'],
                        content=json.loads(node['content']) if isinstance(node['content'], str) else node['content'],
                        type=node['type'],
                        domain=node['domain'],
                        confidence=node['confidence'],
                        importance=node['importance'],
                        access_count=node['access_count'],
                        last_accessed=datetime.fromisoformat(node['last_accessed']),
                        created_at=datetime.fromisoformat(node['created_at']),
                        updated_at=datetime.fromisoformat(node['updated_at']),
                        tags=node['tags'],
                        metadata=json.loads(node['metadata']) if isinstance(node['metadata'], str) else node['metadata']
                    )
                    memories.append(memory)

                return memories

        except Exception as e:
            self.logger.error(f"Neo4j搜索失败: {str(e)}")
            return []

    def _store_to_neo4j(self, memory: Memory):
        """
        存储记忆到Neo4j

        Args:
            memory: 记忆对象
        """
        if not self.driver:
            return

        try:
            with self.driver.session() as session:
                # 序列化内容
                content = json.dumps(memory.content) if not isinstance(memory.content, str) else memory.content
                metadata_json = json.dumps(memory.metadata)

                cypher = """
                MERGE (m:Memory {id: $id})
                SET m.key = $key,
                    m.content = $content,
                    m.type = $type,
                    m.domain = $domain,
                    m.confidence = $confidence,
                    m.importance = $importance,
                    m.access_count = $access_count,
                    m.last_accessed = $last_accessed,
                    m.created_at = $created_at,
                    m.updated_at = $updated_at,
                    m.tags = $tags,
                    m.metadata = $metadata
                """
                params = {
                    'id': memory.id,
                    'key': memory.key,
                    'content': content,
                    'type': memory.type,
                    'domain': memory.domain,
                    'confidence': memory.confidence,
                    'importance': memory.importance,
                    'access_count': memory.access_count,
                    'last_accessed': memory.last_accessed.isoformat(),
                    'created_at': memory.created_at.isoformat(),
                    'updated_at': memory.updated_at.isoformat(),
                    'tags': memory.tags,
                    'metadata': metadata_json
                }

                session.run(cypher, params)

        except Exception as e:
            self.logger.error(f"存储到Neo4j失败: {str(e)}")

    def _update_access_counts(self, memories: List[Memory]):
        """
        更新访问计数

        Args:
            memories: 记忆列表
        """
        now = datetime.now()
        for memory in memories:
            memory.access_count += 1
            memory.last_accessed = now

            # 异步更新到Neo4j
            if self.driver:
                self._update_neo4j_access(memory)

    def _update_neo4j_access(self, memory: Memory):
        """
        更新Neo4j中的访问计数

        Args:
            memory: 记忆对象
        """
        try:
            with self.driver.session() as session:
                cypher = """
                MATCH (m:Memory {id: $id})
                SET m.access_count = $access_count,
                    m.last_accessed = $last_accessed
                """
                session.run(cypher, {
                    'id': memory.id,
                    'access_count': memory.access_count,
                    'last_accessed': memory.last_accessed.isoformat()
                })

        except Exception as e:
            self.logger.error(f"更新访问计数失败: {str(e)}")

    def _limit_cache_size(self):
        """限制缓存大小"""
        if len(self.memory_cache) > self.max_cache_size:
            # 按最后访问时间排序，删除最久未使用的
            sorted_items = sorted(
                self.memory_cache.items(),
                key=lambda x: x[1].last_accessed
            )
            # 删除最老的10%
            remove_count = int(self.max_cache_size * 0.1)
            for i in range(remove_count):
                self.memory_cache.pop(sorted_items[i][0])

    def add_knowledge(self, topic: str, content: str, domain: str = 'general',
                     confidence: float = 1.0, sources: List[str] = None,
                     related_topics: List[str] = None, metadata: Dict[str, Any] = None):
        """
        添加领域知识

        Args:
            topic: 知识主题
            content: 知识内容
            domain: 领域
            confidence: 置信度
            sources: 知识来源
            related_topics: 相关主题
            metadata: 元数据
        """
        knowledge_id = f"know_{datetime.now().timestamp()}_{topic}"

        knowledge = Knowledge(
            id=knowledge_id,
            topic=topic,
            content=content,
            domain=domain,
            confidence=confidence,
            sources=sources or [],
            related_topics=related_topics or [],
            metadata=metadata or {}
        )

        # 添加到缓存
        self.knowledge_cache[knowledge_id] = knowledge

        # 存储为记忆
        self.store(
            key=topic,
            value=knowledge,
            tags=['knowledge', domain],
            domain=domain,
            importance=0.8,
            memory_type='knowledge',
            metadata={'knowledge_id': knowledge_id, 'sources': sources or []}
        )

        self.logger.info(f"添加领域知识: {topic}")

    def add_case(self, title: str, problem: str, solution: str,
                outcome: str, domain: str = 'general',
                success_rate: float = 1.0, complexity: str = 'medium',
                lessons_learned: List[str] = None, tags: List[str] = None,
                metadata: Dict[str, Any] = None):
        """
        添加成功案例

        Args:
            title: 案例标题
            problem: 问题描述
            solution: 解决方案
            outcome: 结果
            domain: 领域
            success_rate: 成功率
            complexity: 复杂度
            lessons_learned: 经验教训
            tags: 标签
            metadata: 元数据
        """
        case_id = f"case_{datetime.now().timestamp()}_{title}"

        case = Case(
            id=case_id,
            title=title,
            problem=problem,
            solution=solution,
            outcome=outcome,
            domain=domain,
            success_rate=success_rate,
            complexity=complexity,
            lessons_learned=lessons_learned or [],
            tags=tags or [],
            metadata=metadata or {}
        )

        # 添加到缓存
        self.case_cache[case_id] = case

        # 存储为记忆
        self.store(
            key=title,
            value=case,
            tags=['case', domain, complexity],
            domain=domain,
            importance=success_rate,
            memory_type='case',
            metadata={'case_id': case_id, 'success_rate': success_rate}
        )

        self.logger.info(f"添加成功案例: {title}")

    def get_knowledge(self, topic: str, domain: str = None) -> List[Knowledge]:
        """
        获取领域知识

        Args:
            topic: 知识主题
            domain: 领域过滤

        Returns:
            List[Knowledge]: 相关知识
        """
        results = []

        for knowledge in self.knowledge_cache.values():
            if domain and knowledge.domain != domain:
                continue

            # 主题匹配
            if topic.lower() in knowledge.topic.lower():
                results.append(knowledge)
            # 相关主题匹配
            elif any(topic.lower() in rt.lower() for rt in knowledge.related_topics):
                results.append(knowledge)

        return results

    def get_cases(self, domain: str = None, complexity: str = None,
                 min_success_rate: float = 0.0) -> List[Case]:
        """
        获取成功案例

        Args:
            domain: 领域过滤
            complexity: 复杂度过滤
            min_success_rate: 最低成功率

        Returns:
            List[Case]: 相关案例
        """
        results = []

        for case in self.case_cache.values():
            if domain and case.domain != domain:
                continue
            if complexity and case.complexity != complexity:
                continue
            if case.success_rate < min_success_rate:
                continue

            results.append(case)

        # 按成功率排序
        results.sort(key=lambda x: x.success_rate, reverse=True)

        return results

    def update_memory(self, memory_id: str, content: Any = None,
                    importance: float = None, metadata: Dict[str, Any] = None):
        """
        更新记忆

        Args:
            memory_id: 记忆ID
            content: 新内容
            importance: 新重要性
            metadata: 新元数据
        """
        if memory_id not in self.memory_cache:
            self.logger.warning(f"记忆不存在: {memory_id}")
            return

        memory = self.memory_cache[memory_id]

        if content is not None:
            memory.content = content
        if importance is not None:
            memory.importance = importance
        if metadata is not None:
            memory.metadata.update(metadata)

        memory.updated_at = datetime.now()

        # 更新到Neo4j
        if self.driver:
            self._update_neo4j(memory)

        self.logger.info(f"更新记忆: {memory_id}")

    def _update_neo4j(self, memory: Memory):
        """
        更新Neo4j中的记忆

        Args:
            memory: 记忆对象
        """
        try:
            with self.driver.session() as session:
                content = json.dumps(memory.content) if not isinstance(memory.content, str) else memory.content
                metadata_json = json.dumps(memory.metadata)

                cypher = """
                MATCH (m:Memory {id: $id})
                SET m.content = $content,
                    m.importance = $importance,
                    m.updated_at = $updated_at,
                    m.metadata = $metadata
                """
                session.run(cypher, {
                    'id': memory.id,
                    'content': content,
                    'importance': memory.importance,
                    'updated_at': memory.updated_at.isoformat(),
                    'metadata': metadata_json
                })

        except Exception as e:
            self.logger.error(f"更新Neo4j失败: {str(e)}")

    def delete_memory(self, memory_id: str):
        """
        删除记忆

        Args:
            memory_id: 记忆ID
        """
        if memory_id in self.memory_cache:
            del self.memory_cache[memory_id]

        # 从Neo4j删除
        if self.driver:
            try:
                with self.driver.session() as session:
                    session.run("MATCH (m:Memory {id: $id}) DELETE m", {'id': memory_id})
            except Exception as e:
                self.logger.error(f"删除记忆失败: {str(e)}")

        self.logger.info(f"删除记忆: {memory_id}")

    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息

        Returns:
            Dict[str, Any]: 统计信息
        """
        domain_count = {}
        type_count = {}

        for memory in self.memory_cache.values():
            domain_count[memory.domain] = domain_count.get(memory.domain, 0) + 1
            type_count[memory.type] = type_count.get(memory.type, 0) + 1

        return {
            'total_memories': len(self.memory_cache),
            'total_knowledge': len(self.knowledge_cache),
            'total_cases': len(self.case_cache),
            'domain_distribution': domain_count,
            'type_distribution': type_count,
            'cache_size': len(self.memory_cache)
        }

    def close(self):
        """关闭数据库连接"""
        if self.driver:
            self.driver.close()
            self.logger.info("全局记忆连接已关闭")