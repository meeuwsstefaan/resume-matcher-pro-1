from __future__ import annotations

from decimal import Decimal

from flask import jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from app.extensions import db
from app.models.company import CompanyMember, CompanyProfile
from app.models.freelancer import FreelancerProfile
from app.models.job import JobPost
from app.models.match import Match
from app.models.user import User, UserRole
from app.services.matcher import score_match
from app.services.matching_bus import emit_company_matches_updated, emit_freelancer_jobs_updated
from . import bp


def _current_user() -> User:
    user_id = int(get_jwt_identity())
    return User.query.get_or_404(user_id)


def _require_role(user: User, role: UserRole) -> None:
    if user.role != role:
        from flask import abort
        abort(403, description=f"{role.value}_role_required")


def _get_company_id_for_user_or_none(user: User) -> int | None:
    membership = CompanyMember.query.filter_by(user_id=user.id).first()
    return membership.company_id if membership else None


def _paginate_params():
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 20))
    except ValueError:
        page, page_size = 1, 20

    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    return page, page_size


def _upsert_match(freelancer_id: int, job_id: int, score: Decimal, explanation: dict) -> Match:
    match = Match.query.filter_by(freelancer_id=freelancer_id, job_id=job_id).first()
    if match is None:
        match = Match(freelancer_id=freelancer_id, job_id=job_id, score=score, explanation=explanation)
        db.session.add(match)
        return match

    match.score = score
    match.explanation = explanation or {}
    return match


def _recompute_for_freelancer(profile: FreelancerProfile) -> dict:
    """
    MVP synchronous recompute:
    - scores freelancer vs all jobs
    - upserts matches
    """
    jobs = JobPost.query.all()
    upserted = 0

    for job in jobs:
        score, explanation = score_match(profile.skills or [], job.tech_stack or [])
        _upsert_match(profile.id, job.id, score, explanation)
        upserted += 1

    db.session.commit()

    emit_freelancer_jobs_updated(profile.id)

    # Notify all impacted companies (simple: all companies owning any job)
    company_ids = {j.company_id for j in jobs}
    for cid in company_ids:
        emit_company_matches_updated(cid)

    return {"upserted": upserted, "jobs_considered": len(jobs)}


def _recompute_for_company(company_id: int) -> dict:
    """
    MVP synchronous recompute:
    - scores all freelancers vs all jobs in the given company
    - upserts matches
    """
    jobs = JobPost.query.filter_by(company_id=company_id).all()
    freelancers = FreelancerProfile.query.all()

    upserted = 0
    for job in jobs:
        for f in freelancers:
            score, explanation = score_match(f.skills or [], job.tech_stack or [])
            _upsert_match(f.id, job.id, score, explanation)
            upserted += 1

    db.session.commit()

    emit_company_matches_updated(company_id)
    for f in freelancers:
        emit_freelancer_jobs_updated(f.id)

    return {"upserted": upserted, "jobs_considered": len(jobs), "freelancers_considered": len(freelancers)}


@bp.post("/recompute")
@jwt_required()
def recompute_matches():
    """
    Recompute matches.
    - freelancer: recompute for self
    - poster: recompute for their company
    """
    user = _current_user()

    if user.role == UserRole.FREELANCER:
        profile = FreelancerProfile.query.filter_by(user_id=user.id).first()
        if not profile:
            return jsonify({"error": "freelancer_profile_required"}), 400

        stats = _recompute_for_freelancer(profile)
        return jsonify({"recomputed": True, "scope": "freelancer", **stats})

    if user.role == UserRole.POSTER:
        company_id = _get_company_id_for_user_or_none(user)
        if company_id is None:
            return jsonify({"error": "company_required"}), 400

        stats = _recompute_for_company(company_id)
        return jsonify({"recomputed": True, "scope": "company", "company_id": company_id, **stats})

    return jsonify({"error": "unsupported_role"}), 403


@bp.get("/freelancer/jobs")
@jwt_required()
def my_matching_jobs():
    """
    Freelancer live report: list matching jobs for the authenticated freelancer.
    Query:
      - min_score (default > 0; score==0 is not considered a match)
      - page, page_size
    """
    user = _current_user()
    _require_role(user, UserRole.FREELANCER)

    profile = FreelancerProfile.query.filter_by(user_id=user.id).first()
    if not profile:
        return jsonify({"error": "freelancer_profile_required"}), 400

    try:
        min_score = Decimal(str(request.args.get("min_score", "0")))
    except Exception:
        min_score = Decimal("0")

    page, page_size = _paginate_params()

    q = (
        db.session.query(Match, JobPost, CompanyProfile)
        .join(JobPost, JobPost.id == Match.job_id)
        .join(CompanyProfile, CompanyProfile.id == JobPost.company_id)
        .filter(Match.freelancer_id == profile.id)
        .order_by(Match.score.desc())
    )

    # Treat score==0 as "not a match"
    if min_score <= Decimal("0"):
        q = q.filter(Match.score > Decimal("0"))
    else:
        q = q.filter(Match.score >= min_score)

    total = q.count()
    rows = q.offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for m, j, c in rows:
        items.append(
            {
                "match_id": m.id,
                "score": str(m.score),
                "explanation": m.explanation,
                "job": {
                    "id": j.id,
                    "company_id": j.company_id,
                    "company_name": c.company_name,
                    "title": j.title,
                    "location": j.location,
                    "work_mode": j.work_mode,
                    "contact_email": j.contact_email,
                    "contact_phone": j.contact_phone,
                    "tech_stack": j.tech_stack or [],
                    "requirements": j.requirements or {},
                    "created_at": j.created_at.isoformat() + "Z" if j.created_at else None,
                },
                "updated_at": m.updated_at.isoformat() + "Z" if m.updated_at else None,
            }
        )

    return jsonify(
        {
            "freelancer_profile_id": profile.id,
            "page": page,
            "page_size": page_size,
            "total": total,
            "items": items,
        }
    )



@bp.get("/company/freelancers")
@jwt_required()
def my_company_matching_freelancers():
    """
    Poster live report: list matching freelancers for jobs in the authenticated poster's company.
    Query:
      - job_id (optional)
      - min_score (default 0.0)
      - page, page_size

    Returns flattened list of matches; frontend can group by job_id.
    """
    user = _current_user()
    _require_role(user, UserRole.POSTER)

    company_id = _get_company_id_for_user_or_none(user)
    if company_id is None:
        return jsonify({"error": "company_required"}), 400

    job_id = request.args.get("job_id")
    try:
        job_id_int = int(job_id) if job_id is not None else None
    except ValueError:
        return jsonify({"error": "invalid_job_id"}), 400

    try:
        min_score = Decimal(str(request.args.get("min_score", "0")))
    except Exception:
        min_score = Decimal("0")

    page, page_size = _paginate_params()

    q = (
        db.session.query(Match, JobPost, FreelancerProfile)
        .join(JobPost, JobPost.id == Match.job_id)
        .join(FreelancerProfile, FreelancerProfile.id == Match.freelancer_id)
        .filter(JobPost.company_id == company_id)
        .order_by(JobPost.id.asc(), Match.score.desc())
    )

    # Treat score==0 as "not a match"
    if min_score <= Decimal("0"):
        q = q.filter(Match.score > Decimal("0"))
    else:
        q = q.filter(Match.score >= min_score)

    if job_id_int is not None:
        q = q.filter(JobPost.id == job_id_int)

    total = q.count()
    rows = q.offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for m, j, f in rows:
        items.append(
            {
                "match_id": m.id,
                "score": str(m.score),
                "explanation": m.explanation,
                "job": {
                    "id": j.id,
                    "title": j.title,
                    "work_mode": j.work_mode,
                    "location": j.location,
                    "tech_stack": j.tech_stack or [],
                },
                "freelancer": {
                    "id": f.id,
                    "full_name": f.full_name,
                    "headline": f.headline,
                    "location": f.location,
                    "work_mode": f.work_mode.value if f.work_mode else None,
                    "price_amount": str(f.price_amount) if f.price_amount is not None else None,
                    "price_currency": f.price_currency,
                    "price_unit": f.price_unit,
                    "skills": f.skills or [],
                    "contact_email": f.contact_email,
                    "contact_phone": f.contact_phone,
                },
                "updated_at": m.updated_at.isoformat() + "Z" if m.updated_at else None,
            }
        )

    return jsonify(
        {
            "company_id": company_id,
            "page": page,
            "page_size": page_size,
            "total": total,
            "items": items,
        }
    )


@bp.get("/me/rooms")
@jwt_required()
def my_socket_rooms():
    """
    Convenience endpoint: tells the frontend which Socket.IO room(s) to join.
    """
    user = _current_user()

    if user.role == UserRole.FREELANCER:
        profile = FreelancerProfile.query.filter_by(user_id=user.id).first()
        if not profile:
            return jsonify({"error": "freelancer_profile_required"}), 400
        return jsonify({"rooms": [f"freelancer:{profile.id}"]})

    if user.role == UserRole.POSTER:
        company_id = _get_company_id_for_user_or_none(user)
        if company_id is None:
            return jsonify({"error": "company_required"}), 400
        return jsonify({"rooms": [f"company:{company_id}"]})

    return jsonify({"rooms": []})