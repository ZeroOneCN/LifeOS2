from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.crud import crud_router
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    FinanceLoanBill,
    FinanceLoanPlatform,
    FinanceRepayment,
    UserProfile,
)
from app.schemas.finance import (
    LoanBillCreate,
    LoanBillRead,
    LoanPlatformCreate,
    LoanPlatformRead,
    RepaymentCreate,
    RepaymentRead,
)

router = APIRouter()


def _platforms_stats(db: Session, days: int, user_id: int, start=None, end=None) -> dict:
    platforms = db.scalars(
        select(FinanceLoanPlatform)
        .where(FinanceLoanPlatform.user_id == user_id)
        .order_by(FinanceLoanPlatform.id)
    ).all()
    detail = []
    for p in platforms:
        bills = db.scalars(
            select(FinanceLoanBill).where(
                FinanceLoanBill.platform_id == p.id,
                FinanceLoanBill.user_id == user_id,
            )
        ).all()
        total_owed = sum(b.amount for b in bills)
        total_paid = sum(b.paid_amount for b in bills)
        detail.append(
            {
                "id": p.id,
                "name": p.name,
                "bill_day": p.bill_day,
                "due_day": p.due_day,
                "credit_limit": p.credit_limit,
                # 容时服务配置：前端平台编辑弹窗需要回填，否则一律显示默认值
                "grace_days": p.grace_days,
                "grace_auto": p.grace_auto,
                "grace_hour": p.grace_hour,
                # 违约金日费率（%/天），前端平台编辑需要回填
                "penalty_rate": p.penalty_rate,
                "total_owed": round(total_owed, 2),
                "total_paid": round(total_paid, 2),
                # 剩余夹紧为非负：浮点累加误差会得到 -0.0
                "remaining": max(0.0, round(total_owed - total_paid, 2)),
                "bill_count": len(bills),
            }
        )
    detail.sort(key=lambda x: -x["remaining"])
    return {
        "total_remaining": round(sum(d["remaining"] for d in detail), 2),
        "platform_count": len(detail),
        "platforms": detail,
    }


def _bill_upcoming_row(
    bill: FinanceLoanBill,
    platform: FinanceLoanPlatform | None,
    now: datetime,
) -> dict:
    """单笔待还账单的展示数据（含容时派生）。

    容时规则与通知扫描保持一致：平台配置了容时天数，且平台「自动生效」或
    该笔账单已申请容时，才把最终还款日顺延；截止时刻为最终还款日当天的
    `grace_hour` 点（0 表示当天结束）。逾期待还状态按最终截止时刻判断，
    因此处于容时窗口内的账单不再显示为逾期。
    """
    grace_days = max(0, platform.grace_days or 0) if platform else 0
    grace_on = bool(
        grace_days and platform and (platform.grace_auto or bill.grace_applied)
    )
    grace_hour = (platform.grace_hour or 0) if platform else 0
    if grace_on:
        final_due = bill.due_date + timedelta(days=grace_days)
        deadline = datetime.combine(
            final_due,
            time(grace_hour, 0) if grace_hour else time(23, 59, 59),
        )
    else:
        final_due = bill.due_date
        deadline = datetime.combine(final_due, time(23, 59, 59))
    overdue = now > deadline
    # 已过原到期日、但仍在容时窗口内：属于「最后一次机会」，单独标记供前端提示。
    in_grace = bool(
        grace_on
        and not overdue
        and now > datetime.combine(bill.due_date, time(23, 59, 59))
    )
    return {
        "id": bill.id,
        "platform_id": bill.platform_id,
        "bill_month": bill.bill_month.isoformat(),
        "due_date": bill.due_date.isoformat(),
        "amount": bill.amount,
        "interest": bill.interest or 0,
        "paid_amount": bill.paid_amount,
        # 剩余夹紧为非负：浮点累加误差会得到 -0.0
        "remaining": max(0.0, round(bill.amount - bill.paid_amount, 2)),
        "status": bill.status,
        "grace_applied": bool(bill.grace_applied),
        "grace_days": grace_days,
        "grace_auto": bool(platform.grace_auto) if platform else False,
        "grace_hour": grace_hour,
        # 容时是否已生效（平台自动生效或该笔账单已申请）
        "grace_on": grace_on,
        # 实际截止日（含容时顺延）；未生效时等于到期日
        "final_due": final_due.isoformat(),
        "in_grace": in_grace,
        "overdue": overdue,
    }


def _bills_stats(db: Session, days: int, user_id: int, start=None, end=None) -> dict:
    now = datetime.now()
    today = now.date()
    rows = db.scalars(
        select(FinanceLoanBill).where(FinanceLoanBill.user_id == user_id)
    ).all()
    platforms = {
        p.id: p
        for p in db.scalars(
            select(FinanceLoanPlatform).where(
                FinanceLoanPlatform.user_id == user_id
            )
        ).all()
    }
    total = sum(r.amount for r in rows)
    paid = sum(r.paid_amount for r in rows)
    total_interest = sum(r.interest or 0 for r in rows)

    by_month: dict[str, float] = {}
    status_count = {"pending": 0, "partial": 0, "cleared": 0}
    for r in rows:
        key = r.bill_month.isoformat()[:7]
        by_month[key] = by_month.get(key, 0.0) + r.amount
        status_count[r.status] = status_count.get(r.status, 0) + 1

    upcoming = [
        _bill_upcoming_row(r, platforms.get(r.platform_id), now)
        for r in rows
        if r.status in ("pending", "partial")
        and r.due_date
        and (r.due_date - today).days <= 30
    ]
    upcoming.sort(key=lambda x: x["due_date"] or "")

    return {
        "total": round(total, 2),
        "paid": round(paid, 2),
        "remaining": max(0.0, round(total - paid, 2)),
        "total_interest": round(total_interest, 2),
        "status": status_count,
        "by_month": [
            {"month": m, "amount": round(a, 2)}
            for m, a in sorted(by_month.items(), key=lambda x: x[0], reverse=True)
        ],
        "upcoming": upcoming,
    }


loan_platforms_router = crud_router(
    prefix="/finance/loan-platforms",
    tag="finance-loan-platforms",
    model=FinanceLoanPlatform,
    create_schema=LoanPlatformCreate,
    read_schema=LoanPlatformRead,
    order_by=FinanceLoanPlatform.id,
    stats_func=_platforms_stats,
)
router.include_router(loan_platforms_router)


def _recalc_bill_totals(db: Session, bill: FinanceLoanBill) -> None:
    """按账单的全部还款明细重算已还额与状态。

    口径与 `POST /finance/repayments` 一致（注意与债务侧的落库口径相反）：
    账单 `amount` 是实付、`discount` 另计，故
    `paid_amount = Σ repayments(amount + discount)`；
    写入接口收的是 payable（本次应付），落库前由 `_derive_amounts` 推导实付。
    状态规则：`amount − paid_amount ≤ 1e-2` → cleared，`paid_amount > 0` → partial，
    否则 pending。容时/逾期属展示层派生，不写入账务。
    """
    reps = db.scalars(
        select(FinanceRepayment).where(
            FinanceRepayment.bill_id == bill.id,
            FinanceRepayment.user_id == bill.user_id,
        )
    ).all()
    # 已还 = 实付 + 优惠（优惠券/抵扣同样抵减欠款）；取整到分，避免浮点累加误差（如 1823.0300000000002）
    bill.paid_amount = round(sum((r.amount or 0) + (r.discount or 0) for r in reps), 2)
    if bill.amount - bill.paid_amount <= 1e-2:
        bill.status = "cleared"
    elif bill.paid_amount > 0:
        bill.status = "partial"
    else:
        bill.status = "pending"


def _sync_bill(db: Session, bill_id: int | None, user_id: int) -> None:
    if not bill_id:
        return
    bill = db.get(FinanceLoanBill, bill_id)
    if not bill or bill.user_id != user_id:
        return
    _recalc_bill_totals(db, bill)


def _bill_on_update(db: Session, obj, data: dict, before: dict) -> None:
    """仅当本次 PUT 真的修改了应付额 amount 时，才重算已还额与状态。

    改平台、账单月、到期日、备注、手工已还额等字段均不触发重算。
    """
    if "amount" not in data:
        return
    old_amount = before.get("amount")
    if old_amount is not None and float(obj.amount or 0) == float(old_amount or 0):
        return
    _recalc_bill_totals(db, obj)


loan_bills_router = crud_router(
    prefix="/finance/loan-bills",
    tag="finance-loan-bills",
    model=FinanceLoanBill,
    create_schema=LoanBillCreate,
    read_schema=LoanBillRead,
    order_by=FinanceLoanBill.bill_month,
    date_column="bill_month",
    stats_func=_bills_stats,
    on_update=_bill_on_update,
)
router.include_router(loan_bills_router)


repayments_router = APIRouter(prefix="/finance/repayments", tags=["finance-repayments"])


def _derive_amounts(payable: float, discount: float | None) -> tuple[float, float, float]:
    """按「应付 − 优惠 = 实付」推导落库金额。

    Args:
        payable: 本次应付（含优惠）。
        discount: 优惠金额（券/抵扣/减免）。

    Returns:
        (应付, 优惠, 实付)，三者均取整到分。

    Raises:
        HTTPException: 优惠大于应付时返回 400。
    """
    due = round(payable, 2)
    dsc = round(discount or 0, 2)
    if dsc > due + 1e-6:
        raise HTTPException(status_code=400, detail="优惠不能大于本次应付")
    return due, dsc, max(0.0, round(due - dsc, 2))


@repayments_router.get("", response_model=list[RepaymentRead])
def list_repayments(
    bill_id: int | None = None,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    stmt = (
        select(FinanceRepayment)
        .where(FinanceRepayment.user_id == user.id)
        .order_by(FinanceRepayment.repay_date.desc())
    )
    if bill_id:
        stmt = stmt.where(FinanceRepayment.bill_id == bill_id)
    return db.scalars(stmt).all()


@repayments_router.post("", response_model=RepaymentRead, status_code=201)
def create_repayment(
    payload: RepaymentCreate,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    if not payload.bill_id:
        raise HTTPException(status_code=400, detail="还款必须关联账单")
    bill = db.get(FinanceLoanBill, payload.bill_id)
    if not bill or bill.user_id != user.id:
        raise HTTPException(status_code=404, detail="账单不存在")
    payable, discount, actual = _derive_amounts(payload.payable, payload.discount)
    remaining = round(bill.amount - bill.paid_amount, 2)
    if payable > remaining + 1e-2:
        raise HTTPException(status_code=400, detail=f"本次应付不能超过剩余欠款 {remaining:.2f}")
    obj = FinanceRepayment(
        user_id=user.id,
        bill_id=payload.bill_id,
        repay_date=payload.repay_date,
        amount=actual,
        discount=discount,
        method=payload.method,
        note=payload.note,
    )
    db.add(obj)
    db.flush()  # 先刷新到数据库，_sync_bill 查询时才能看到新记录
    _sync_bill(db, payload.bill_id, user.id)
    db.commit()
    db.refresh(obj)
    return obj


@repayments_router.get("/stats")
def repayment_stats(
    days: int = Query(30, ge=1, le=3650),
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    since = date.today() - timedelta(days=days - 1)
    rows = db.scalars(
        select(FinanceRepayment).where(
            FinanceRepayment.user_id == user.id,
            FinanceRepayment.repay_date >= since,
        )
    ).all()
    by_month: dict[str, float] = {}
    for r in rows:
        key = r.repay_date.isoformat()[:7]
        by_month[key] = by_month.get(key, 0.0) + r.amount
    # 还款总额（实付，不含优惠）+ 优惠合计，用于分析
    total_paid = sum(r.amount or 0 for r in rows)
    total_discount = sum(r.discount or 0 for r in rows)
    return {
        "days": days,
        "total_repaid": round(total_paid, 2),
        "total_paid": round(total_paid, 2),
        "total_discount": round(total_discount, 2),
        "count": len(rows),
        "by_month": [
            {"month": m, "amount": round(a, 2)}
            for m, a in sorted(by_month.items(), key=lambda x: x[0], reverse=True)
        ],
    }


@repayments_router.put("/{item_id}", response_model=RepaymentRead)
def update_repayment(
    item_id: int,
    payload: RepaymentCreate,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    obj = db.get(FinanceRepayment, item_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(status_code=404, detail="记录不存在")
    if not payload.bill_id:
        raise HTTPException(status_code=400, detail="还款必须关联账单")
    bill = db.get(FinanceLoanBill, payload.bill_id)
    if not bill or bill.user_id != user.id:
        raise HTTPException(status_code=404, detail="账单不存在")
    old_bill_id = obj.bill_id
    payable, discount, actual = _derive_amounts(payload.payable, payload.discount)
    # 可用额度按「目标账单」的其余明细计算；切换账单时不能沿用旧账单的明细
    others = db.scalars(
        select(FinanceRepayment).where(
            FinanceRepayment.bill_id == payload.bill_id,
            FinanceRepayment.id != item_id,
            FinanceRepayment.user_id == user.id,
        )
    ).all()
    other_sum = sum((o.amount or 0) + (o.discount or 0) for o in others)
    if payable > bill.amount - other_sum + 1e-2:
        raise HTTPException(status_code=400, detail="本次应付不能超过剩余欠款")
    obj.bill_id = payload.bill_id
    obj.repay_date = payload.repay_date
    obj.amount = actual
    obj.discount = discount
    obj.method = payload.method
    obj.note = payload.note
    db.flush()  # 先刷新到数据库，_sync_bill 查询时才能看到更新后的值
    # 换账单时旧账单也要重算，否则旧账单的已还额会残留
    _sync_bill(db, old_bill_id, user.id)
    _sync_bill(db, obj.bill_id, user.id)
    db.commit()
    db.refresh(obj)
    return obj


@repayments_router.delete("/{item_id}", status_code=204)
def delete_repayment(
    item_id: int,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    obj = db.get(FinanceRepayment, item_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(status_code=404, detail="记录不存在")
    db.delete(obj)
    db.flush()  # 先刷新到数据库，_sync_bill 查询时才能排除已删除的记录
    _sync_bill(db, obj.bill_id, user.id)
    db.commit()
    return None


router.include_router(repayments_router)
