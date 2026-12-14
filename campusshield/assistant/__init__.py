"""Dekhbal.ai — RAG Knowledge Assistant Package (Phase 25)"""

from campusshield.assistant.knowledge_base import KnowledgeChunk, build_knowledge_chunks
from campusshield.assistant.rag import CampusShieldRAG, DekhbalRAG

__all__ = [
    "DekhbalRAG",
    "CampusShieldRAG",
    "KnowledgeChunk",
    "build_knowledge_chunks",
]
