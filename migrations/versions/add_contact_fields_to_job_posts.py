"""add contact fields to job_posts

Revision ID: e3b1c44298fc
Revises: d8c6578adf1d
Create Date: 2026-02-23
"""
from alembic import op
import sqlalchemy as sa

revision = "e3b1c44298fc"
down_revision = "d8c6578adf1d"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("job_posts", sa.Column("contact_email", sa.String(length=255), nullable=True))
    op.add_column("job_posts", sa.Column("contact_phone", sa.String(length=50), nullable=True))


def downgrade():
    op.drop_column("job_posts", "contact_phone")
    op.drop_column("job_posts", "contact_email")