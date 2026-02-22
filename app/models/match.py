from datetime import datetime

from app.extensions import db


class Match(db.Model):
    __tablename__ = "matches"

    id = db.Column(db.Integer, primary_key=True)

    freelancer_id = db.Column(db.Integer, db.ForeignKey("freelancer_profiles.id"), nullable=False, index=True)
    job_id = db.Column(db.Integer, db.ForeignKey("job_posts.id"), nullable=False, index=True)

    score = db.Column(db.Numeric(6, 3), nullable=False, default=0)
    explanation = db.Column(db.JSON, nullable=False, default=dict)  # why matched (skills overlap, etc.)

    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("freelancer_id", "job_id", name="uq_match_freelancer_job"),
    )

    job = db.relationship("JobPost", back_populates="matches")