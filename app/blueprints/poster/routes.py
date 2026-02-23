from __future__ import annotations

import secrets
from datetime import datetime

from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.company import CompanyMember, CompanyMemberRole, CompanyProfile
from app.models.company_invite import CompanyInvite, InviteStatus
from app.models.job import JobPost
from app.models.user import User, UserRole
from . import bp


def _current_user() -> User:
    user_id = int(get_jwt_identity())
    return User.query.get_or_404(user_id)


def _require_poster(user: User) -> None:
    if user.role != UserRole.POSTER:
        from flask import abort
        abort(403, description="poster_role_required")


def _get_user_company_id_or_none(user: User) -> int | None:
    membership = CompanyMember.query.filter_by(user_id=user.id).first()
    return membership.company_id if membership else None


@bp.post("/company")
@jwt_required()
def create_company():
    """
    Create the caller's company and set caller as OWNER.
    Enforces: a POSTER user can only have one company membership.
    """
    user = _current_user()
    _require_poster(user)

    if _get_user_company_id_or_none(user) is not None:
        return jsonify({"error": "poster_already_has_company"}), 409

    payload = request.get_json(force=True)
    company = CompanyProfile(
        company_name=payload.get("company_name", "").strip(),
        website=payload.get("website"),
        location=payload.get("location"),
        contact_name=payload.get("contact_name"),
        contact_email=payload.get("contact_email"),
    )
    if not company.company_name:
        return jsonify({"error": "company_name_required"}), 400

    db.session.add(company)
    db.session.flush()

    membership = CompanyMember(company_id=company.id, user_id=user.id, member_role=CompanyMemberRole.OWNER)
    db.session.add(membership)
    db.session.commit()

    return jsonify({"company_id": company.id, "company_name": company.company_name}), 201


@bp.get("/company")
@jwt_required()
def get_my_company():
    user = _current_user()
    _require_poster(user)

    company_id = _get_user_company_id_or_none(user)
    if company_id is None:
        return jsonify({"company": None})

    company = CompanyProfile.query.get_or_404(company_id)
    return jsonify({
        "company": {
            "id": company.id,
            "company_name": company.company_name,
            "website": company.website,
            "location": company.location,
            "contact_name": company.contact_name,
            "contact_email": company.contact_email,
        }
    })

@bp.put("/company")
@jwt_required()
def update_my_company():
    """
    Update the authenticated poster's company profile.
    Only OWNER/ADMIN can update.
    """
    user = _current_user()
    _require_poster(user)

    company_id = _get_user_company_id_or_none(user)
    if company_id is None:
        return jsonify({"error": "company_required"}), 400

    my_membership = CompanyMember.query.filter_by(user_id=user.id, company_id=company_id).first()
    if not my_membership or my_membership.member_role not in {CompanyMemberRole.OWNER, CompanyMemberRole.ADMIN}:
        return jsonify({"error": "insufficient_permissions"}), 403

    company = CompanyProfile.query.get_or_404(company_id)
    payload = request.get_json(force=True) or {}

    company_name = (payload.get("company_name") or "").strip()
    if company_name:
        company.company_name = company_name

    if "website" in payload:
        company.website = (payload.get("website") or "").strip() or None
    if "location" in payload:
        company.location = (payload.get("location") or "").strip() or None
    if "contact_name" in payload:
        company.contact_name = (payload.get("contact_name") or "").strip() or None
    if "contact_email" in payload:
        company.contact_email = (payload.get("contact_email") or "").strip() or None

    if not (company.company_name or "").strip():
        return jsonify({"error": "company_name_required"}), 400

    db.session.commit()

    return jsonify(
        {
            "updated": True,
            "company": {
                "id": company.id,
                "company_name": company.company_name,
                "website": company.website,
                "location": company.location,
                "contact_name": company.contact_name,
                "contact_email": company.contact_email,
            },
        }
    )

@bp.post("/company/invites")
@jwt_required()
def invite_member_by_email():
    """
    Invite another user by email to join your company.
    MVP: returns token + accept_url (you can email it via a provider later).
    """
    user = _current_user()
    _require_poster(user)

    company_id = _get_user_company_id_or_none(user)
    if company_id is None:
        return jsonify({"error": "company_required"}), 400

    # Only OWNER/ADMIN can invite
    my_membership = CompanyMember.query.filter_by(user_id=user.id, company_id=company_id).first()
    if not my_membership or my_membership.member_role not in {CompanyMemberRole.OWNER, CompanyMemberRole.ADMIN}:
        return jsonify({"error": "insufficient_permissions"}), 403

    payload = request.get_json(force=True)
    email = (payload.get("email") or "").strip().lower()
    invited_role = (payload.get("role") or "member").strip().lower()

    if not email:
        return jsonify({"error": "email_required"}), 400
    if invited_role not in {"owner", "admin", "member"}:
        return jsonify({"error": "invalid_role"}), 400

    invited_user = User.query.filter_by(email=email).first()
    if invited_user and invited_user.role != UserRole.POSTER:
        return jsonify({"error": "invited_user_must_be_poster"}), 409

    token = secrets.token_urlsafe(32)
    invite = CompanyInvite(
        company_id=company_id,
        email=email,
        token=token,
        invited_role=invited_role,
        status=InviteStatus.PENDING,
    )
    db.session.add(invite)
    db.session.commit()

    return jsonify({
        "invite_id": invite.id,
        "email": invite.email,
        "role": invite.invited_role,
        "status": invite.status.value,
        "token": invite.token,
        "accept_url": f"/api/posters/company/invites/accept?token={invite.token}",
        "expires_at": invite.expires_at.isoformat() + "Z",
    }), 201


@bp.post("/company/invites/accept")
@jwt_required()
def accept_invite():
    """
    Accept an invitation for the current user.
    Enforces: user can only be in one company total.
    """
    user = _current_user()

    token = request.args.get("token") or (request.get_json(silent=True) or {}).get("token")
    if not token:
        return jsonify({"error": "token_required"}), 400

    invite = CompanyInvite.query.filter_by(token=token).first()
    if not invite:
        return jsonify({"error": "invalid_token"}), 404

    if invite.status != InviteStatus.PENDING:
        return jsonify({"error": "invite_not_pending", "status": invite.status.value}), 409

    if datetime.now() >= invite.expires_at:
        invite.status = InviteStatus.EXPIRED
        db.session.commit()
        return jsonify({"error": "invite_expired"}), 409

    if user.email.strip().lower() != invite.email.strip().lower():
        return jsonify({"error": "invite_email_mismatch"}), 403

    if _get_user_company_id_or_none(user) is not None:
        return jsonify({"error": "user_already_in_company"}), 409

    membership = CompanyMember(
        company_id=invite.company_id,
        user_id=user.id,
        member_role=CompanyMemberRole(invite.invited_role),
    )
    db.session.add(membership)

    invite.status = InviteStatus.ACCEPTED
    invite.accepted_at = datetime.now()

    db.session.commit()

    return jsonify({
        "accepted": True,
        "company_id": invite.company_id,
        "member_role": membership.member_role.value,
    })


@bp.post("/company/jobs/bulk")
@jwt_required()
def bulk_create_jobs():
    user = _current_user()
    _require_poster(user)

    company_id = _get_user_company_id_or_none(user)
    if company_id is None:
        return jsonify({"error": "company_required"}), 400

    payload = request.get_json(force=True)
    jobs = payload.get("jobs")
    if not isinstance(jobs, list) or not jobs:
        return jsonify({"error": "jobs_array_required"}), 400

    created_ids = []
    for j in jobs:
        title = (j.get("title") or "").strip()
        description = (j.get("description") or "").strip()
        if not title or not description:
            return jsonify({"error": "each_job_requires_title_and_description"}), 400

        job = JobPost(
            company_id=company_id,
            title=title,
            description=description,
            location=j.get("location"),
            work_mode=j.get("work_mode"),
            contact_email=(j.get("contact_email") or None),
            contact_phone=(j.get("contact_phone") or None),
            requirements=j.get("requirements") or {},
            tech_stack=j.get("tech_stack") or [],
        )
        db.session.add(job)
        db.session.flush()
        created_ids.append(job.id)

    db.session.commit()

    # Matching recompute and socket emit should be triggered here (sync MVP; async later)
    return jsonify({"created_job_ids": created_ids}), 201


@bp.get("/company/jobs")
@jwt_required()
def list_company_jobs():
    user = _current_user()
    _require_poster(user)

    company_id = _get_user_company_id_or_none(user)
    if company_id is None:
        return jsonify({"error": "company_required"}), 400

    page = max(int(request.args.get("page", 1)), 1)
    per_page = min(max(int(request.args.get("per_page", 20)), 1), 100)

    q = JobPost.query.filter_by(company_id=company_id).order_by(JobPost.created_at.desc(), JobPost.id.desc())
    pagination = q.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify(
        {
            "jobs": [
                {
                    "id": j.id,
                    "title": j.title,
                    "description": j.description,
                    "location": j.location,
                    "work_mode": j.work_mode,
                    "contact_email": j.contact_email,
                    "contact_phone": j.contact_phone,
                    "requirements": j.requirements,
                    "tech_stack": j.tech_stack,
                    "created_at": j.created_at.isoformat() + "Z",
                    "updated_at": j.updated_at.isoformat() + "Z",
                }
                for j in pagination.items
            ],
            "pagination": {
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
                "pages": pagination.pages,
                "has_next": pagination.has_next,
                "has_prev": pagination.has_prev,
            },
        }
    )

@bp.post("/register")
def register():
    payload = request.get_json(force=True)

    role = payload.get("role")
    email = payload.get("email")
    password = payload.get("password")

    if role not in {r.value for r in UserRole}:
        return jsonify({"error": "invalid_role"}), 400
    if not email or not password:
        return jsonify({"error": "email_and_password_required"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email_already_used"}), 409

    user = User(email=email, role=UserRole(role))
    user.set_password(password)

    db.session.add(user)
    db.session.flush()

    if user.role == UserRole.POSTER:
        company = CompanyProfile(
            user_id=user.id,
            company_name=email.split("@")[0],
            contact_email=email,
        )
        db.session.add(company)
        db.session.flush()

        db.session.add(
            CompanyMember(
                company_id=company.id,
                user_id=user.id,
                member_role=CompanyMemberRole.OWNER,
            )
        )

    db.session.commit()

    return jsonify({"id": user.id, "email": user.email, "role": user.role.value}), 201


@bp.get("/company/invites/preview")
def preview_invite():
    """
    Public (no auth) preview endpoint for UX:
    - lets a user see what the invite is for before logging in / accepting
    - does NOT reveal any sensitive company info beyond name
    """
    token = request.args.get("token")
    if not token:
        return jsonify({"error": "token_required"}), 400

    invite = CompanyInvite.query.filter_by(token=token).first()
    if not invite:
        return jsonify({"error": "invalid_token"}), 404

    company = CompanyProfile.query.get(invite.company_id)
    company_name = company.company_name if company else None

    now = datetime.now()
    computed_status = invite.status.value
    if invite.status == InviteStatus.PENDING and now >= invite.expires_at:
        computed_status = InviteStatus.EXPIRED.value

    return jsonify({
        "invite": {
            "email": invite.email,
            "role": invite.invited_role,
            "company_id": invite.company_id,
            "company_name": company_name,
            "status": computed_status,
            "expires_at": invite.expires_at.isoformat() + "Z",
        }
    })


@bp.post("/company/invites/<int:invite_id>/revoke")
@jwt_required()
def revoke_invite(invite_id: int):
    """
    Revoke an invitation (OWNER/ADMIN only).
    Only affects pending invites; accepted/expired/revoked cannot be revoked again.
    """
    user = _current_user()
    _require_poster(user)

    company_id = _get_user_company_id_or_none(user)
    if company_id is None:
        return jsonify({"error": "company_required"}), 400

    my_membership = CompanyMember.query.filter_by(user_id=user.id, company_id=company_id).first()
    if not my_membership or my_membership.member_role not in {CompanyMemberRole.OWNER, CompanyMemberRole.ADMIN}:
        return jsonify({"error": "insufficient_permissions"}), 403

    invite = CompanyInvite.query.get_or_404(invite_id)
    if invite.company_id != company_id:
        return jsonify({"error": "invite_not_in_your_company"}), 403

    if invite.status != InviteStatus.PENDING:
        return jsonify({"error": "invite_not_pending", "status": invite.status.value}), 409

    invite.status = InviteStatus.REVOKED
    db.session.commit()

    return jsonify({
        "revoked": True,
        "invite_id": invite.id,
        "status": invite.status.value,
    })
