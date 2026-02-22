import enum
from datetime import datetime

from app.extensions import db


class WorkMode(str, enum.Enum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    EMPLOYEE = "employee"


class FreelancerProfile(db.Model):
    __tablename__ = "freelancer_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)

    full_name = db.Column(db.String(255), nullable=False)
    location = db.Column(db.String(255), nullable=True)
    contact_email = db.Column(db.String(255), nullable=True)
    contact_phone = db.Column(db.String(50), nullable=True)

    work_mode = db.Column(db.Enum(WorkMode, name="work_mode"), nullable=False, default=WorkMode.REMOTE)
    price_amount = db.Column(db.Numeric(12, 2), nullable=True)
    price_currency = db.Column(db.String(10), nullable=True, default="USD")
    price_unit = db.Column(db.String(32), nullable=True, default="hour")  # hour/month/etc

    skills = db.Column(db.JSON, nullable=False, default=list)  # normalized skill tokens
    headline = db.Column(db.String(280), nullable=True)

    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)

    user = db.relationship("User", back_populates="freelancer_profile")
    resumes = db.relationship("Resume", back_populates="freelancer", cascade="all, delete-orphan")