from datetime import datetime

from app.extensions import db


class Resume(db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    freelancer_id = db.Column(db.Integer, db.ForeignKey("freelancer_profiles.id"), nullable=False, index=True)

    original_filename = db.Column(db.String(255), nullable=False)
    stored_path = db.Column(db.String(1024), nullable=False)        # data/in/resumes/...
    parsed_text_path = db.Column(db.String(1024), nullable=True)    # data/out/parsed_resumes/...
    mime_type = db.Column(db.String(128), nullable=True)

    parse_status = db.Column(db.String(32), nullable=False, default="pending")  # pending/parsed/failed
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)

    freelancer = db.relationship("FreelancerProfile", back_populates="resumes")