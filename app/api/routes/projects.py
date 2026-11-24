from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import DBSession, CurrentUser
from app.schemas.common import ErrorResponse
from app.schemas.projects import ProjectCreate, ProjectList, ProjectRead, ProjectUpdate
from app.services import projects

router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
    responses={
        401: {"description": "Missing or invalid Bearer token"},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    data: ProjectCreate, session: DBSession, user: CurrentUser
) -> ProjectRead:
    return projects.create_project(session, data, user_id=user.id)


@router.get("", response_model=ProjectList)
def list_projects(
    session: DBSession,
    user: CurrentUser,
    search: str | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ProjectList:
    return projects.list_projects(session, search, offset, limit, user_id=user.id)


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: UUID, session: DBSession, user: CurrentUser) -> ProjectRead:
    return projects.get_project(session, project_id, user_id=user.id)


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: UUID, data: ProjectUpdate, session: DBSession, user: CurrentUser
) -> ProjectRead:
    return projects.update_project(session, project_id, data, user_id=user.id)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: UUID, session: DBSession, user: CurrentUser) -> Response:
    projects.delete_project(session, project_id, user_id=user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
