from __future__ import annotations

import enum
from datetime import datetime, timedelta

from app.extensions import db


class InviteStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"
    EXPIRED = "expired"


class CompanyInvite(db.Model):
    __tablename__ = "company_invites"

    id = db.Column(db.Integer, primary_key=True)

    company_id = db.Column(db.Integer, db.ForeignKey("company_profiles.id"), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    token = db.Column(db.String(255), unique=True, nullable=False, index=True)

    invited_role = db.Column(
        db.Enum("owner", "admin", "member", name="company_invited_role"),
        nullable=False,
        default="member",
    )

    status = db.Column(db.Enum(InviteStatus, name="invite_status"), nullable=False, default=InviteStatus.PENDING)

    expires_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now + timedelta(days=7))
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=True)