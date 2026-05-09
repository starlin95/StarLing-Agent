"""
知识图谱模块
管理和查询知识图谱数据
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
import logging


class KnowledgeGraph:
    """知识图谱管理器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: List[Dict[str, Any]] = []

    def add_node(self, node_id: str, properties: Dict[str, Any]):
        self.nodes[node_id] = {
            'id': node_id,
            'properties': properties,
            'created_at': datetime.now().isoformat()
        }

    def add_edge(self, source: str, target: str, relation: str, properties: Dict[str, Any] = None):
        self.edges.append({
            'source': source,
            'target': target,
            'relation': relation,
            'properties': properties or {}
        })

    def query(self, pattern: Dict[str, Any]) -> List[Dict[str, Any]]:
        results = []
        for node_id, node in self.nodes.items():
            match = True
            for key, value in pattern.items():
                if node.get('properties', {}).get(key) != value:
                    match = False
                    break
            if match:
                results.append(node)
        return results

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        return self.nodes.get(node_id)

    def get_related(self, node_id: str, relation: str = None) -> List[Dict[str, Any]]:
        related = []
        for edge in self.edges:
            if edge['source'] == node_id:
                if relation is None or edge['relation'] == relation:
                    target = self.nodes.get(edge['target'])
                    if target:
                        related.append(target)
        return related
