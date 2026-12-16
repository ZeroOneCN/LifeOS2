"""add interest column to finance_debt_payments

Revision ID: 9bdf29a2ad66
Revises: d3f6a8b1c4e2
Create Date: 2026-12-16 16:09:35.810861

背景：
    ORM 模型 FinanceDebtPayment 声明了 interest 列，但历史迁移只在
    finance_loan_bills 上建过同名列，finance_debt_payments 从未添加，
    导致 GET /api/v1/finance/debts/{id}/payments 查询 MySQL 报
    1054 Unknown column 'finance_debt_payments.interest' -> 500。

说明：
    本文件由 alembic autogenerate 生成后手工精简。
    autogenerate 同时输出了大量与本次故障无关的既有漂移
    （多张表 Float->Double、server_default 变化等），属基线迁移与模型
    之间的历史差异，且在线上改列类型风险高，故只保留 add_column。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "9bdf29a2ad66"
down_revision: Union[str, Sequence[str], None] = "d3f6a8b1c4e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """补上 finance_debt_payments.interest 列。"""
    op.add_column(
        "finance_debt_payments",
        sa.Column("interest", sa.Double(), nullable=True),
    )


def downgrade() -> None:
    """回滚：删除该列。"""
    op.drop_column("finance_debt_payments", "interest")
