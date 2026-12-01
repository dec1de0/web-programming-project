"""Persist AI provenance and findings categories without storing submissions."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    for name, type_, default in [
        ("analyzer", sa.String(20), "rules"),
        ("model", sa.String(100), ""),
        ("summary", sa.Text(), ""),
        ("input_label", sa.String(150), ""),
    ]:
        op.add_column(
            "audits", sa.Column(name, type_, nullable=False, server_default=default)
        )
        op.alter_column("audits", name, server_default=None)
    op.add_column(
        "findings",
        sa.Column(
            "category", sa.String(30), nullable=False, server_default="best_practices"
        ),
    )
    op.execute(
        "UPDATE findings SET category = CASE "
        "WHEN rule_id IN ('unsafe_call', 'hardcoded_secret') THEN 'security' "
        "WHEN rule_id IN ('syntax_error', 'long_function') THEN 'code_quality' "
        "WHEN rule_id IN ('missing_label', 'low_contrast', 'small_text', 'small_target') THEN 'accessibility' "
        "ELSE 'best_practices' END"
    )
    op.alter_column("findings", "category", server_default=None)
    op.create_check_constraint(
        "ck_audit_analyzer", "audits", "analyzer IN ('rules', 'deepseek')"
    )
    op.create_check_constraint(
        "ck_finding_category",
        "findings",
        "category IN ('code_quality','security','performance','best_practices','visual_design','usability','accessibility')",
    )


def downgrade():
    op.drop_constraint("ck_finding_category", "findings", type_="check")
    op.drop_constraint("ck_audit_analyzer", "audits", type_="check")
    op.drop_column("findings", "category")
    for name in ("analyzer", "model", "summary", "input_label"):
        op.drop_column("audits", name)
