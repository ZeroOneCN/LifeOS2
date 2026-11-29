"""账单应付额变更联动测试：PUT /finance/loan-bills/{id} 改 amount 后重算 paid_amount / status。"""

from datetime import date, datetime
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes.finance.loans import _bill_upcoming_row
from app.api.routes.finance.loans import router as loans_router
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import FinanceLoanBill, FinanceRepayment


def _make_client(db) -> TestClient:
    """构造挂载网贷借还路由的测试客户端。

    Args:
        db: 已绑定测试会话的 Session 实例。

    Returns:
        覆盖了数据库与当前用户的 TestClient。
    """
    app = FastAPI()
    app.include_router(loans_router)

    def _override_db():
        """把路由的数据库依赖指到测试会话。"""
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1)
    return TestClient(app)


def _seed_bill(
    db,
    *,
    amount: float,
    paid_amount: float,
    status: str,
    repay: float,
    discount: float = 0.0,
) -> FinanceLoanBill:
    """插入一条账单及对应还款明细。

    Args:
        db: 测试会话。
        amount: 应付额（实付口径）。
        paid_amount: 存储的已还额。
        status: 存储状态。
        repay: 还款明细的实付金额。
        discount: 还款明细另计的优惠金额。

    Returns:
        已 flush 的账单实体。
    """
    bill = FinanceLoanBill(
        user_id=1,
        platform_id=None,
        bill_month=date(2026, 11, 1),
        due_date=date(2026, 11, 20),
        amount=amount,
        interest=0,
        paid_amount=paid_amount,
        status=status,
        grace_applied=False,
        note="测试账单",
    )
    db.add(bill)
    db.flush()
    if repay:
        db.add(
            FinanceRepayment(
                user_id=1,
                bill_id=bill.id,
                repay_date=date(2026, 11, 5),
                amount=repay,
                discount=discount,
                note=None,
            )
        )
        db.flush()
    return bill


def _payload(bill: FinanceLoanBill, **overrides) -> dict:
    """按前端编辑弹窗的完整字段构造 PUT 请求体。

    Args:
        bill: 账单实体。
        **overrides: 需要覆盖的字段。

    Returns:
        可直接作为 PUT 请求体的字段字典。
    """
    data = {
        "platform_id": bill.platform_id,
        "bill_month": bill.bill_month.isoformat(),
        "due_date": bill.due_date.isoformat() if bill.due_date else None,
        "amount": bill.amount,
        "interest": bill.interest,
        "paid_amount": bill.paid_amount,
        "status": bill.status,
        "grace_applied": bool(bill.grace_applied),
        "note": bill.note,
    }
    data.update(overrides)
    return data


def test_update_amount_up_from_cleared_returns_partial(db_session):
    """改大应付额后已还额不变，状态由 cleared 回到 partial。"""
    bill = _seed_bill(
        db_session, amount=100, paid_amount=100, status="cleared", repay=100
    )
    client = _make_client(db_session)

    resp = client.put(
        f"/finance/loan-bills/{bill.id}",
        json=_payload(bill, amount=120, paid_amount=100, status="cleared"),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["paid_amount"] == 100
    assert body["status"] == "partial"


def test_update_amount_below_paid_stays_cleared(db_session):
    """改小到低于已还额时状态变 cleared，且已还额按还款明细保持不变。"""
    bill = _seed_bill(
        db_session, amount=100, paid_amount=50, status="partial", repay=45, discount=5
    )
    client = _make_client(db_session)

    resp = client.put(
        f"/finance/loan-bills/{bill.id}",
        json=_payload(bill, amount=40),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["paid_amount"] == 50  # Σ(amount + discount) = 45 + 5
    assert body["status"] == "cleared"


def test_update_amount_exactly_equal_paid_is_cleared(db_session):
    """改到恰好等于已还额时容差内判定为 cleared。"""
    bill = _seed_bill(
        db_session, amount=100, paid_amount=50, status="partial", repay=50
    )
    client = _make_client(db_session)

    resp = client.put(
        f"/finance/loan-bills/{bill.id}",
        json=_payload(bill, amount=50),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["paid_amount"] == 50
    assert body["status"] == "cleared"


def test_update_other_fields_keeps_paid_amount(db_session):
    """只改备注等非应付额字段时不触发重算，保留手工维护的已还额。"""
    bill = _seed_bill(
        db_session, amount=100, paid_amount=30, status="partial", repay=50
    )
    client = _make_client(db_session)

    resp = client.put(
        f"/finance/loan-bills/{bill.id}",
        json=_payload(bill, note="改个备注"),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["paid_amount"] == 30
    assert body["status"] == "partial"


def _repay_payload(bill_id: int, payable: float, discount: float = 0.0) -> dict:
    """构造还款写入请求体：只传应付与优惠，实付由后端推导。

    Args:
        bill_id: 关联账单 id。
        payable: 本次应付（含优惠）。
        discount: 优惠金额。

    Returns:
        可直接作为 POST/PUT 请求体的字段字典。
    """
    return {
        "bill_id": bill_id,
        "repay_date": date(2026, 11, 7).isoformat(),
        "payable": payable,
        "discount": discount,
        "method": "微信",
        "note": None,
    }


def test_create_repayment_derives_actual_from_payable(db_session):
    """新增还款：后端按「应付 − 优惠」落库实付，并按应付冲减账单。"""
    bill = _seed_bill(db_session, amount=100, paid_amount=0, status="pending", repay=0)
    client = _make_client(db_session)

    resp = client.post(
        "/finance/repayments",
        json=_repay_payload(bill.id, payable=100, discount=10),
    )

    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["amount"] == 90  # 实付
    assert body["payable"] == 100
    assert body["discount"] == 10
    db_session.refresh(bill)
    assert bill.paid_amount == 100  # Σ(实付 + 优惠)
    assert bill.status == "cleared"

    listed = client.get(f"/finance/repayments?bill_id={bill.id}")
    assert listed.status_code == 200, listed.text
    assert listed.json()[0]["payable"] == 100


def test_create_repayment_rejects_discount_above_payable(db_session):
    """优惠大于应付时拒绝写入，账单不被冲减。"""
    bill = _seed_bill(db_session, amount=100, paid_amount=0, status="pending", repay=0)
    client = _make_client(db_session)

    resp = client.post(
        "/finance/repayments",
        json=_repay_payload(bill.id, payable=100, discount=101),
    )

    assert resp.status_code == 400
    db_session.refresh(bill)
    assert bill.paid_amount == 0
    assert bill.status == "pending"


def test_create_repayment_accepts_legacy_amount_payload(db_session):
    """旧版客户端只传 amount（实付）：按 payable = amount + discount 兼容，落库实付不变。"""
    bill = _seed_bill(db_session, amount=100, paid_amount=0, status="pending", repay=0)
    client = _make_client(db_session)

    resp = client.post(
        "/finance/repayments",
        json={
            "bill_id": bill.id,
            "repay_date": date(2026, 11, 7).isoformat(),
            "amount": 90,
            "discount": 10,
            "method": "微信",
        },
    )

    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["amount"] == 90
    assert body["payable"] == 100
    db_session.refresh(bill)
    assert bill.paid_amount == 100
    assert bill.status == "cleared"


def test_update_repayment_accepts_legacy_amount_payload(db_session):
    """旧版客户端编辑还款只传 amount：同样按 payable 还原后重算。"""
    bill = _seed_bill(
        db_session, amount=100, paid_amount=100, status="cleared", repay=90, discount=10
    )
    repayment = db_session.scalars(
        select(FinanceRepayment).where(FinanceRepayment.bill_id == bill.id)
    ).all()[0]
    client = _make_client(db_session)

    resp = client.put(
        f"/finance/repayments/{repayment.id}",
        json={
            "bill_id": bill.id,
            "repay_date": date(2026, 11, 7).isoformat(),
            "amount": 75,
            "discount": 20,
        },
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["amount"] == 75
    assert body["payable"] == 95
    db_session.refresh(bill)
    assert bill.paid_amount == 95
    assert bill.status == "partial"


def test_create_repayment_without_any_payable_field_is_rejected(db_session):
    """新旧字段都不传时报 422，不落库。"""
    bill = _seed_bill(db_session, amount=100, paid_amount=0, status="pending", repay=0)
    client = _make_client(db_session)

    resp = client.post(
        "/finance/repayments",
        json={"bill_id": bill.id, "repay_date": date(2026, 11, 7).isoformat()},
    )

    assert resp.status_code == 422
    db_session.refresh(bill)
    assert bill.paid_amount == 0


def test_update_repayment_recomputes_actual_and_bill(db_session):
    """编辑还款：改应付与优惠后重算实付与账单已还额。"""
    bill = _seed_bill(
        db_session, amount=100, paid_amount=100, status="cleared", repay=90, discount=10
    )
    repayment = db_session.scalars(
        select(FinanceRepayment).where(FinanceRepayment.bill_id == bill.id)
    ).all()[0]
    client = _make_client(db_session)

    resp = client.put(
        f"/finance/repayments/{repayment.id}",
        json=_repay_payload(bill.id, payable=95, discount=20),
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["amount"] == 75
    assert body["payable"] == 95
    db_session.refresh(bill)
    assert bill.paid_amount == 95
    assert bill.status == "partial"


def test_update_repayment_switches_bill_and_resyncs_both(db_session):
    """编辑时换绑账单：新旧账单的已还额都要重算，旧账单不能残留。"""
    old_bill = _seed_bill(
        db_session, amount=100, paid_amount=100, status="cleared", repay=90, discount=10
    )
    new_bill = _seed_bill(
        db_session, amount=200, paid_amount=0, status="pending", repay=0
    )
    repayment = db_session.scalars(
        select(FinanceRepayment).where(FinanceRepayment.bill_id == old_bill.id)
    ).all()[0]
    client = _make_client(db_session)

    resp = client.put(
        f"/finance/repayments/{repayment.id}",
        json=_repay_payload(new_bill.id, payable=50),
    )

    assert resp.status_code == 200, resp.text
    db_session.refresh(old_bill)
    db_session.refresh(new_bill)
    assert old_bill.paid_amount == 0
    assert old_bill.status == "pending"
    assert new_bill.paid_amount == 50
    assert new_bill.status == "partial"


def _grace_bill(**overrides) -> SimpleNamespace:
    """构造只用于容时派生的一笔待还账单。"""
    base = dict(
        id=1,
        platform_id=1,
        bill_month=date(2026, 11, 1),
        due_date=date(2026, 11, 28),
        amount=100.0,
        interest=0.0,
        paid_amount=0.0,
        status="pending",
        grace_applied=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_bill_upcoming_row_auto_grace_not_overdue():
    """平台容时自动生效：过了到期日但未到最终截止时刻，应标记容时中而不是逾期。"""
    platform = SimpleNamespace(grace_days=4, grace_auto=True, grace_hour=17)
    row = _bill_upcoming_row(_grace_bill(), platform, datetime(2026, 11, 29, 10, 0))
    assert row["grace_on"] is True
    assert row["final_due"] == "2026-12-02"
    assert row["in_grace"] is True
    assert row["overdue"] is False


def test_bill_upcoming_row_applied_grace_and_expired():
    """已申请容时同样顺延；超过最终截止时刻后才恢复为逾期。"""
    platform = SimpleNamespace(grace_days=3, grace_auto=False, grace_hour=0)
    applied = _bill_upcoming_row(
        _grace_bill(grace_applied=True), platform, datetime(2026, 11, 29, 10, 0)
    )
    assert applied["in_grace"] is True
    assert applied["overdue"] is False

    not_applied = _bill_upcoming_row(
        _grace_bill(), platform, datetime(2026, 11, 29, 10, 0)
    )
    assert not_applied["grace_on"] is False
    assert not_applied["final_due"] == "2026-11-28"
    assert not_applied["overdue"] is True

    expired = _bill_upcoming_row(
        _grace_bill(grace_applied=True), platform, datetime(2026, 12, 5, 10, 0)
    )
    assert expired["in_grace"] is False
    assert expired["overdue"] is True
