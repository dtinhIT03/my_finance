"""add_users_and_scope_user_data

Revision ID: 8f83e1b6c2d4
Revises: 2af0f41376ea
Create Date: 2026-07-11 00:00:00.000000
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8f83e1b6c2d4"
down_revision: str | None = "2af0f41376ea"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


DEFAULT_USER_ROWS = [
    {
        "username": "ericnguyen",
        "password_hash": "8113f84ee6b814468d601c4aec28444359d961b407a90e4fd4f61adb506af58a",
    },
    {
        "username": "doanquy",
        "password_hash": "ab40c209bb8cc04b9feea41420c69110ca26a3ea2ddec01cfe40d21f3a1444c4",
    },
]


def _eric_user_id() -> int:
    connection = op.get_bind()
    user_id = connection.execute(
        sa.text("SELECT id FROM users WHERE username = :username"),
        {"username": "ericnguyen"},
    ).scalar_one()
    return int(user_id)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_username"), "users", ["username"], unique=True)

    users_table = sa.table(
        "users",
        sa.column("username", sa.String(length=64)),
        sa.column("password_hash", sa.String(length=64)),
    )
    op.bulk_insert(users_table, DEFAULT_USER_ROWS)
    eric_user_id = _eric_user_id()

    op.add_column("budget_months", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("daily_checkins", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("push_subscriptions", sa.Column("user_id", sa.Integer(), nullable=True))

    connection = op.get_bind()
    connection.execute(sa.text("UPDATE budget_months SET user_id = :user_id"), {"user_id": eric_user_id})
    connection.execute(sa.text("UPDATE daily_checkins SET user_id = :user_id"), {"user_id": eric_user_id})
    connection.execute(sa.text("UPDATE push_subscriptions SET user_id = :user_id"), {"user_id": eric_user_id})

    op.drop_index(op.f("ix_budget_months_month"), table_name="budget_months")
    with op.batch_alter_table("budget_months", recreate="always") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
        batch_op.create_foreign_key(op.f("fk_budget_months_user_id_users"), "users", ["user_id"], ["id"])
        batch_op.create_unique_constraint(op.f("uq_budget_months_user_id"), ["user_id", "month"])
    op.create_index(op.f("ix_budget_months_month"), "budget_months", ["month"], unique=False)
    op.create_index(op.f("ix_budget_months_user_id"), "budget_months", ["user_id"], unique=False)

    with op.batch_alter_table("daily_checkins", recreate="always") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
        batch_op.drop_constraint(op.f("uq_daily_checkins_checkin_date"), type_="unique")
        batch_op.create_foreign_key(op.f("fk_daily_checkins_user_id_users"), "users", ["user_id"], ["id"])
        batch_op.create_unique_constraint(op.f("uq_daily_checkins_user_id"), ["user_id", "checkin_date"])
    op.create_index(op.f("ix_daily_checkins_user_id"), "daily_checkins", ["user_id"], unique=False)

    with op.batch_alter_table("push_subscriptions", recreate="always") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
        batch_op.create_foreign_key(op.f("fk_push_subscriptions_user_id_users"), "users", ["user_id"], ["id"])
    op.create_index(op.f("ix_push_subscriptions_user_id"), "push_subscriptions", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_push_subscriptions_user_id"), table_name="push_subscriptions")
    with op.batch_alter_table("push_subscriptions", recreate="always") as batch_op:
        batch_op.drop_constraint(op.f("fk_push_subscriptions_user_id_users"), type_="foreignkey")
        batch_op.drop_column("user_id")

    op.drop_index(op.f("ix_daily_checkins_user_id"), table_name="daily_checkins")
    with op.batch_alter_table("daily_checkins", recreate="always") as batch_op:
        batch_op.drop_constraint(op.f("uq_daily_checkins_user_id"), type_="unique")
        batch_op.drop_constraint(op.f("fk_daily_checkins_user_id_users"), type_="foreignkey")
        batch_op.drop_column("user_id")
        batch_op.create_unique_constraint(op.f("uq_daily_checkins_checkin_date"), ["checkin_date"])

    op.drop_index(op.f("ix_budget_months_user_id"), table_name="budget_months")
    op.drop_index(op.f("ix_budget_months_month"), table_name="budget_months")
    with op.batch_alter_table("budget_months", recreate="always") as batch_op:
        batch_op.drop_constraint(op.f("uq_budget_months_user_id"), type_="unique")
        batch_op.drop_constraint(op.f("fk_budget_months_user_id_users"), type_="foreignkey")
        batch_op.drop_column("user_id")
    op.create_index(op.f("ix_budget_months_month"), "budget_months", ["month"], unique=True)

    op.drop_index(op.f("ix_users_username"), table_name="users")
    op.drop_table("users")
