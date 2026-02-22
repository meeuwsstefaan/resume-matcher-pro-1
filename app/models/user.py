import enum
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class UserRole(str, enum.Enum):
    FREELANCER = "freelancer"
    POSTER = "poster"
    ADMIN = "admin"


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.Enum(UserRole, name="user_role"), nullable=False)

    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)

    freelancer_profile = db.relationship("FreelancerProfile", back_populates="user", uselist=False)
    company_profile = db.relationship("CompanyProfile", back_populates="user", uselist=False)
    company_memberships = db.relationship("CompanyMember", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)