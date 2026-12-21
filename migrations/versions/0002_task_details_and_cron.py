"""task details and cron heartbeat"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("automation_settings", sa.Column("cron_at", sa.Float(), nullable=True))
    op.add_column("automation_tasks", sa.Column("error", sa.Text(), nullable=True))
    op.add_column("automation_tasks", sa.Column("started", sa.Float(), nullable=True))
    op.add_column("automation_tasks", sa.Column("ended", sa.Float(), nullable=True))


def downgrade():
    op.drop_column("automation_tasks", "ended")
    op.drop_column("automation_tasks", "started")
    op.drop_column("automation_tasks", "error")
    op.drop_column("automation_settings", "cron_at")
