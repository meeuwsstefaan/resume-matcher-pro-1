from datetime import datetime

from app.extensions import db


class JobPost(db.Model):
    __tablename__ = "job_posts"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company_profiles.id"), nullable=False, index=True)

    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)

    location = db.Column(db.String(255), nullable=True)
    work_mode = db.Column(db.String(32), nullable=True)  # remote/hybrid/employee (string to avoid enum drift)

    contact_email = db.Column(db.String(255), nullable=True)
    contact_phone = db.Column(db.String(50), nullable=True)

    requirements = db.Column(db.JSON, nullable=False, default=dict)  # { "must": [...], "nice": [...], ... }
    tech_stack = db.Column(db.JSON, nullable=False, default=list)    # normalized stack tokens

    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)

    company = db.relationship("CompanyProfile", back_populates="jobs")
    matches = db.relationship("Match", back_populates="job", cascade="all, delete-orphan")
