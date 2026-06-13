from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile

from backend.schemas import KnowledgePreflightResponse, KnowledgeStatusResponse, KnowledgeUploadResponse
from backend.service import KnowledgeService, get_knowledge_service


router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


@router.get("/status", response_model=KnowledgeStatusResponse)
async def knowledge_status(
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeStatusResponse:
    return knowledge_service.status()


@router.post("/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge(
    files: Annotated[list[UploadFile], File(...)],
    tenant_id: Annotated[str | None, Form()] = None,
    user_id: Annotated[str | None, Form()] = None,
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeUploadResponse:
    return await knowledge_service.upload_files(files=files, tenant_id=tenant_id, user_id=user_id)


@router.post("/preflight", response_model=KnowledgePreflightResponse)
async def preflight_knowledge(
    files: Annotated[list[UploadFile], File(...)],
    tenant_id: Annotated[str | None, Form()] = None,
    user_id: Annotated[str | None, Form()] = None,
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgePreflightResponse:
    return await knowledge_service.preflight_files(files=files, tenant_id=tenant_id, user_id=user_id)
