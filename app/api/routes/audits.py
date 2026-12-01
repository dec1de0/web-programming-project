from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Body, Query, status

from app.api.dependencies import DBSession, CurrentUser
from app.schemas.audits import (
    AuditList,
    AuditRead,
    CodeAuditCreate,
    DesignAuditCreate,
    ReportRead,
)
from app.schemas.common import ErrorResponse
from app.schemas.ai import AIAuditCreate
from app.services import ai, audits, findings

router = APIRouter(
    tags=["Audits"],
    responses={
        401: {"description": "Missing or invalid Bearer token"},
        404: {"model": ErrorResponse},
    },
)


@router.post(
    "/projects/{project_id}/audits",
    response_model=AuditRead,
    status_code=status.HTTP_201_CREATED,
)
def create_audit(
    project_id: UUID,
    data: Annotated[CodeAuditCreate | DesignAuditCreate, Body(discriminator="kind")],
    session: DBSession,
    user: CurrentUser,
) -> AuditRead:
    return audits.create_audit(session, project_id, data, user_id=user.id)


@router.get("/projects/{project_id}/audits", response_model=AuditList)
def list_audits(
    project_id: UUID,
    session: DBSession,
    user: CurrentUser,
    kind: Literal["code", "design"] | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AuditList:
    return audits.list_audits(session, project_id, kind, offset, limit, user_id=user.id)


@router.get("/audits/{audit_id}", response_model=AuditRead)
def get_audit(audit_id: UUID, session: DBSession, user: CurrentUser) -> AuditRead:
    return audits.get_audit(session, audit_id, user_id=user.id)


@router.get("/audits/{audit_id}/report", response_model=ReportRead)
def get_report(audit_id: UUID, session: DBSession, user: CurrentUser) -> ReportRead:
    return findings.get_report(session, audit_id, user_id=user.id)


@router.post(
    "/projects/{project_id}/ai-audits",
    response_model=AuditRead,
    status_code=201,
    responses={
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def create_ai_audit(
    project_id: UUID, data: AIAuditCreate, session: DBSession, user: CurrentUser
):
    return ai.create_ai_audit(session, project_id, data, user_id=user.id)


@router.get("/capabilities", tags=["Configuration"])
def get_capabilities():
    return ai.capabilities()
