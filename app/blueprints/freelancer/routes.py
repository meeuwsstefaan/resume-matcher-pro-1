from __future__ import annotations

import os
import uuid
from datetime import datetime
from decimal import Decimal

from flask import current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.freelancer import FreelancerProfile, WorkMode
from app.models.job import JobPost
from app.models.match import Match
from app.models.resume import Resume
from app.models.user import User, UserRole
from app.services.matcher import score_match
from app.services.matching_bus import emit_freelancer_jobs_updated
from app.services.resume_parser import parse_resume_file
from app.services.skill_extractor import extract_skills
from . import bp


def _current_user() -> User:
    user_id = int(get_jwt_identity())
    assert isinstance(user_id, int), "user_id must be an integer"
    assert user_id > 0, "user_id must be positive"
    print(f"user_id={user_id}")
    assert (User.query.filter_by(id=user_id).first() is not None), f"User with id={user_id} not found in database"
    print(f"User with id={user_id} found in database, role={User.query.filter_by(id=user_id).first().role}")
    return User.query.get_or_404(user_id)


def _require_freelancer(user: User) -> None:
    if user.role != UserRole.FREELANCER:
        from flask import abort

        abort(403, description="freelancer_role_required")


def _get_or_create_profile(user: User) -> FreelancerProfile:
    profile = FreelancerProfile.query.filter_by(user_id=user.id).first()
    if profile:
        return profile

    # Minimal defaults; caller should update via PUT
    profile = FreelancerProfile(
        user_id=user.id,
        full_name=user.email.split("@")[0],
        work_mode=WorkMode.REMOTE,
        skills=[],
    )
    db.session.add(profile)
    db.session.flush()
    return profile


def _upsert_match(freelancer_id: int, job_id: int, score: Decimal, explanation: dict) -> Match:
    match = Match.query.filter_by(freelancer_id=freelancer_id, job_id=job_id).first()
    if match is None:
        match = Match(freelancer_id=freelancer_id, job_id=job_id, score=score, explanation=explanation or {})
        db.session.add(match)
        return match

    match.score = score
    match.explanation = explanation or {}
    return match


def _recompute_matches_for_freelancer(profile: FreelancerProfile, top_n: int = 5) -> dict:
    """
    Synchronous recompute for the freelancer:
    - scores freelancer vs all jobs
    - upserts matches
    - returns a small summary for the UI
    """
    jobs = JobPost.query.all()
    upserted = 0

    scored_rows: list[tuple[Decimal, dict, JobPost]] = []
    for job in jobs:
        score, explanation = score_match(profile.skills or [], job.tech_stack or [])
        _upsert_match(profile.id, job.id, score, explanation)
        upserted += 1
        scored_rows.append((score, explanation, job))

    db.session.commit()

    scored_rows.sort(key=lambda r: r[0], reverse=True)
    top = scored_rows[: max(0, int(top_n))]

    matches_top = []
    for score, explanation, job in top:
        matches_top.append(
            {
                "job": {
                    "id": job.id,
                    "company_id": job.company_id,
                    "title": job.title,
                    "location": job.location,
                    "work_mode": job.work_mode,
                },
                "score": str(score),
                "explanation": explanation or {},
            }
        )

    return {
        "upserted": upserted,
        "jobs_considered": len(jobs),
        "matches_top": matches_top,
    }


@bp.post("/me/resume")
@jwt_required()
def upload_resume():
    """
    Upload a resume file (PDF/DOCX recommended).
    - Stores raw file into data/in/resumes
    - Parses text into data/out/parsed_resumes
    - Extracts skills (keyword MVP) and updates freelancer profile.skills (REPLACE behavior)
    - Recomputes matches synchronously and returns a summary

    Safety: if parsing yields empty text, do NOT overwrite existing skills.
    """
    user = _current_user()
    print(f"Freelancer resume uploaded for user={user.id}.")

    _require_freelancer(user)
    profile = _get_or_create_profile(user)

    if "file" not in request.files:
        return jsonify({"error": "file_required"}), 400

    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "file_required"}), 400

    original_filename = secure_filename(f.filename)
    if not original_filename:
        return jsonify({"error": "invalid_filename"}), 400

    upload_dir = current_app.config["RESUME_UPLOAD_DIR"]
    os.makedirs(upload_dir, exist_ok=True)

    ext = os.path.splitext(original_filename)[1].lower()
    stored_filename = f"{profile.id}_{uuid.uuid4().hex}{ext}"
    stored_path = os.path.join(upload_dir, stored_filename)

    f.save(stored_path)

    resume = Resume(
        freelancer_id=profile.id,
        original_filename=original_filename,
        stored_path=stored_path,
        mime_type=f.mimetype,
        parse_status="pending",
    )
    db.session.add(resume)
    db.session.flush()

    parsed = parse_resume_file(stored_path, mime_type=f.mimetype)
    parsed_dir = current_app.config["PARSED_RESUME_DIR"]
    os.makedirs(parsed_dir, exist_ok=True)

    parsed_text_path = os.path.join(parsed_dir, f"{resume.id}.txt")
    with open(parsed_text_path, "w", encoding="utf-8") as out:
        out.write(parsed.text or "")

    resume.parsed_text_path = parsed_text_path
    resume.parse_status = "parsed" if (parsed.text or "").strip() else "failed"

    if not profile.full_name:
        return jsonify({"error": "full_name_required"}), 400

    extracted_skills: list[str] = []
    skills_added: list[str] = []
    skills_removed: list[str] = []
    match_summary: dict | None = None

    skills_updated = False
    skills_not_updated_reason: str | None = None

    parsed_text = (parsed.text or "").strip()

    if parsed_text:
        extracted_skills = extract_skills(profile.full_name, parsed_text)

        existing = set(profile.skills or [])
        extracted_set = set(extracted_skills)

        # Replace behavior (not union) — only when we have non-empty parsed text.
        profile.skills = sorted(extracted_set)

        skills_added = sorted(extracted_set - existing)
        skills_removed = sorted(existing - extracted_set)

        profile.updated_at = datetime.now()

        db.session.commit()

        skills_updated = True

        match_summary = _recompute_matches_for_freelancer(profile, top_n=5)

        emit_freelancer_jobs_updated(profile.id)

    else:
        # Do not wipe skills if parsing failed / produced empty text.
        skills_not_updated_reason = (
            "resume_parse_failed_or_empty_text"
            if resume.parse_status != "parsed"
            else "parsed_text_empty"
        )
        db.session.commit()

    return jsonify(
        {
            "uploaded": True,
            "resume": {
                "id": resume.id,
                "original_filename": resume.original_filename,
                "mime_type": resume.mime_type,
                "parse_status": resume.parse_status,
                "warnings": parsed.warnings,
            },
            "skills_found": extracted_skills,
            "skills_added": skills_added,
            "skills_removed": skills_removed,
            "skills_updated": skills_updated,
            "skills_not_updated_reason": skills_not_updated_reason,
            "match_summary": match_summary,
        }
    ), 201