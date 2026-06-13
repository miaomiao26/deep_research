from functools import lru_cache

from backend.config import AppSettings
from .knowledge_service import KnowledgeService
from .workflow_service import WorkflowService


@lru_cache(maxsize=1)
def get_workflow_service() -> WorkflowService:
    settings = AppSettings()
    return WorkflowService(config_path=settings.config_path)


@lru_cache(maxsize=1)
def get_knowledge_service() -> KnowledgeService:
    settings = AppSettings()
    return KnowledgeService(config_path=settings.config_path)


__all__ = ["KnowledgeService", "WorkflowService", "get_knowledge_service", "get_workflow_service"]
