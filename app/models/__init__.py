from .user import User
from .freelancer import FreelancerProfile
from .company import CompanyProfile, CompanyMember
from .company_invite import CompanyInvite
from .job import JobPost
from .resume import Resume
from .match import Match

# Contains SQLAlchemy models like User, and likely enums like UserRole.
# These models define your database tables and relationships.
# The app factory will bind these models to the Flask app.
# The app factory imports models so Alembic "sees" them for migration autogeneration.
# (Models are "what data looks like" and how it's stored.

__all__ = [
    "User",
    "FreelancerProfile",
    "CompanyProfile",
    "CompanyMember",
    "CompanyInvite",
    "JobPost",
    "Resume",
    "Match",
]