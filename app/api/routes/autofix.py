from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from app.api.dependencies import CurrentUser, DBSession
from app.errors import ResourceNotFound
from app.models import FixProposal, Review
from app.schemas.autofix import (
    Connection,
    GenerateRequest,
    PublishRequest,
    ReviewRequest,
)
from app.services import autofix, github, projects

router = APIRouter(tags=["Repository AutoFix"])


@router.post("/github/connect")
def connect(data: Connection, user: CurrentUser):
    token = data.token.get_secret_value()
    repo = github.access(data.repository_url, token)
    _, _, entries = github.tree(token, repo)
    return {
        "repo": repo,
        "files": [
            {
                "path": entry["path"],
                "size": entry.get("size"),
                "reason": github.skip_reason(entry),
            }
            for entry in entries
        ],
    }


@router.get("/projects/{project_id}/reviews")
def list_reviews(project_id: UUID, session: DBSession, user: CurrentUser):
    projects.get_project(session, project_id, user_id=user.id)
    reviews = session.scalars(
        select(Review)
        .where(
            Review.project_id == project_id,
        )
        .order_by(Review.created_at.desc(), Review.id)
        .limit(50)
    )
    return [
        {
            "id": review.id,
            "kind": review.kind,
            "label": review.data["repo"]["repository"]
            if review.kind == "repository"
            else review.data["pages"][0],
            "created_at": review.created_at,
        }
        for review in reviews
    ]


@router.post("/projects/{project_id}/repository-review", status_code=201)
def review_repository(
    project_id: UUID, data: ReviewRequest, session: DBSession, user: CurrentUser
):
    return autofix.public_review(
        autofix.create_review(session, project_id, data, user.id)
    )


@router.get("/reviews/{review_id}")
def get_review(review_id: UUID, session: DBSession, user: CurrentUser):
    review = autofix.owned_review(session, review_id, user.id, "repository")
    result = autofix.public_review(review)
    result["project_id"] = review.project_id
    result["proposals"] = list(
        session.scalars(
            select(FixProposal.id)
            .where(
                FixProposal.review_id == review.id,
            )
            .order_by(FixProposal.created_at.desc(), FixProposal.id)
            .limit(20)
        )
    )
    return result


@router.post("/reviews/{review_id}/generate-fixes", status_code=201)
def generate(
    review_id: UUID, data: GenerateRequest, session: DBSession, user: CurrentUser
):
    review = autofix.owned_review(session, review_id, user.id, "repository", lock=True)
    return autofix.public_proposal(
        review, autofix.generate(session, review, data.finding_ids, user.id)
    )


@router.get("/reviews/{review_id}/proposals/{proposal_id}")
def get_proposal(
    review_id: UUID, proposal_id: UUID, session: DBSession, user: CurrentUser
):
    review = autofix.owned_review(session, review_id, user.id, "repository")
    proposal = session.get(FixProposal, proposal_id)
    if not proposal or proposal.review_id != review.id:
        raise ResourceNotFound("Proposal not found in this review.")
    return autofix.public_proposal(review, proposal)


@router.post("/reviews/{review_id}/publish")
def publish(
    review_id: UUID, data: PublishRequest, session: DBSession, user: CurrentUser
):
    review = autofix.owned_review(session, review_id, user.id, "repository", lock=True)
    return autofix.publish(session, review, data)
