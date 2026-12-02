from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DBSession
from app.schemas.website import WebsiteRequest
from app.services import autofix, website

router = APIRouter(tags=["Live Website Review"])


@router.post("/projects/{project_id}/website-review", status_code=201)
def analyze(
    project_id: UUID, data: WebsiteRequest, session: DBSession, user: CurrentUser
):
    return website.public_review(
        website.create_review(session, project_id, data, user.id)
    )


@router.get("/website-reviews/{review_id}")
def get_review(review_id: UUID, session: DBSession, user: CurrentUser):
    return website.public_review(
        autofix.owned_review(session, review_id, user.id, "website")
    )
