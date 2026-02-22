import enum
from datetime import datetime

from app.extensions import db


class CompanyProfile(db.Model):
    __tablename__ = "company_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)

    company_name = db.Column(db.String(255), nullable=False)
    website = db.Column(db.String(255), nullable=True)
    location = db.Column(db.String(255), nullable=True)

    contact_name = db.Column(db.String(255), nullable=True)
    contact_email = db.Column(db.String(255), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    user = db.relationship("User", back_populates="company_profile")
    members = db.relationship("CompanyMember", back_populates="company", cascade="all, delete-orphan")
    jobs = db.relationship("JobPost", back_populates="company", cascade="all, delete-orphan")


class CompanyMemberRole(str, enum.Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


class CompanyMember(db.Model):
    __tablename__ = "company_members"

    id = db.Column(db.Integer, primary_key=True)

    company_id = db.Column(db.Integer, db.ForeignKey("company_profiles.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    member_role = db.Column(
        db.Enum(CompanyMemberRole, name="company_member_role"),
        nullable=False,
        default=CompanyMemberRole.MEMBER,
    )

    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("company_id", "user_id", name="uq_company_member"),
    )

    company = db.relationship("CompanyProfile", back_populates="members")
    user = db.relationship("User", back_populates="company_memberships")