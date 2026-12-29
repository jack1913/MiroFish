"""
图谱构建服务
接口2：把文档写入知识图谱
"""

import uuid
from typing import Dict, Any, List, Optional, Callable

from ..utils.graph_store import get_graph_store
from ..utils.locale import get_language_instruction, t


class GraphBuilderService:
    """
    图谱构建服务
    负责构建和读取知识图谱
    """

    def __init__(self):
        self.store = get_graph_store()

    def create_graph(
        self,
        ontology: Dict[str, Any],
        *,
        graph_id_callback: Optional[Callable[[str], None]] = None,
    ) -> str:
        """Create a graph that extracts the given ontology and return its ID."""

        graph_id = f"mirofish_{uuid.uuid4().hex[:16]}"
        # Let the caller persist the ID first, so a later reset can always find
        # and delete the graph.
        if graph_id_callback:
            graph_id_callback(graph_id)
        self.store.set_ontology(graph_id, ontology)
        return graph_id

    def add_chunks(
        self,
        graph_id: str,
        chunks: List[str],
        progress_callback: Optional[Callable[[str, float], None]] = None,
    ) -> None:
        """Extract every document chunk into the graph."""

        if not chunks:
            raise ValueError("At least one text chunk is required")

        def report(completed: int, total: int) -> None:
            if progress_callback:
                progress_callback(
                    t('progress.graphProcessing', completed=completed, total=total),
                    completed / total,
                )

        report(0, len(chunks))
        self.store.add_texts(
            graph_id,
            chunks,
            source_description="MiroFish source document chunk",
            language_instruction=get_language_instruction(),
            progress_callback=report,
        )

    def get_graph_data(self, graph_id: str) -> Dict[str, Any]:
        """
        获取完整图谱数据（包含详细信息）
        
        Args:
            graph_id: 图谱ID
            
        Returns:
            包含nodes和edges的字典，包括时间信息、属性等详细数据
        """
        nodes = self.store.get_nodes(graph_id)
        edges = self.store.get_edges(graph_id)

        # 创建节点映射用于获取节点名称
        node_map = {}
        for node in nodes:
            node_map[node.uuid] = node.name or ""
        
        nodes_data = []
        for node in nodes:
            # 获取创建时间
            created_at = getattr(node, 'created_at', None)
            if created_at:
                created_at = str(created_at)
            
            nodes_data.append({
                "uuid": node.uuid,
                "name": node.name,
                "labels": node.labels or [],
                "summary": node.summary or "",
                "attributes": node.attributes or {},
                "created_at": created_at,
            })
        
        edges_data = []
        for edge in edges:
            # 获取时间信息
            created_at = getattr(edge, 'created_at', None)
            valid_at = getattr(edge, 'valid_at', None)
            invalid_at = getattr(edge, 'invalid_at', None)
            expired_at = getattr(edge, 'expired_at', None)
            
            # 获取 episodes
            episodes = getattr(edge, 'episodes', None) or getattr(edge, 'episode_ids', None)
            if episodes and not isinstance(episodes, list):
                episodes = [str(episodes)]
            elif episodes:
                episodes = [str(e) for e in episodes]
            
            # 获取 fact_type
            fact_type = getattr(edge, 'fact_type', None) or edge.name or ""
            
            edges_data.append({
                "uuid": edge.uuid,
                "name": edge.name or "",
                "fact": edge.fact or "",
                "fact_type": fact_type,
                "source_node_uuid": edge.source_node_uuid,
                "target_node_uuid": edge.target_node_uuid,
                "source_node_name": node_map.get(edge.source_node_uuid, ""),
                "target_node_name": node_map.get(edge.target_node_uuid, ""),
                "attributes": edge.attributes or {},
                "created_at": str(created_at) if created_at else None,
                "valid_at": str(valid_at) if valid_at else None,
                "invalid_at": str(invalid_at) if invalid_at else None,
                "expired_at": str(expired_at) if expired_at else None,
                "episodes": episodes or [],
            })
        
        return {
            "graph_id": graph_id,
            "nodes": nodes_data,
            "edges": edges_data,
            "node_count": len(nodes_data),
            "edge_count": len(edges_data),
        }
    
    def delete_graph(self, graph_id: str):
        """删除图谱"""
        self.store.delete_graph(graph_id)
