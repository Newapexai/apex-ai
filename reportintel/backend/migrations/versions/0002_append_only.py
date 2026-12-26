"""predictions, outcomes and the audit log cannot be changed afterwards"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None
TABLES = ("predictions", "outcomes", "audit_log")


def upgrade():
    op.execute("""CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'table % is append-only', TG_TABLE_NAME; END $$""")
    for t in TABLES:
        op.execute(f"CREATE TRIGGER {t}_append_only BEFORE UPDATE OR DELETE ON {t} FOR EACH ROW EXECUTE FUNCTION refuse_change()")
        op.execute(f"CREATE TRIGGER {t}_no_truncate BEFORE TRUNCATE ON {t} FOR EACH STATEMENT EXECUTE FUNCTION refuse_change()")


def downgrade():
    for t in TABLES:
        op.execute(f"DROP TRIGGER {t}_append_only ON {t}")
        op.execute(f"DROP TRIGGER {t}_no_truncate ON {t}")
    op.execute("DROP FUNCTION refuse_change()")
