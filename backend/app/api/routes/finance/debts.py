from datetime import date
from decimal import ROUND_DOWN, Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.api.crud import crud_router
from app.models import FinanceDebt, FinanceDebtPayment, FinanceLoanBill, FinanceLoanPlatform, UserProfile
from app.schemas.finance import (
    DebtCreate,
    DebtRead,
    DebtRepayPayload,
)

router = APIRouter()


def _t2(value: float | None) -> float:
    """金额截断到 2 位小数（向零截断，不四舍五入）。

    先用 round(v, 6) 消除二进制浮点噪声（如 28834.159999999996），
    再按字符串精确截断到分，避免业务上多算 0.01。
    """
    if value is None:
        return 0.0
    normalized = Decimal(str(round(float(value), 6)))
    return float(normalized.quantize(Decimal("0.01"), rounding=ROUND_DOWN))


def _debt_stats(db: Session, days: int, user_id: int) -> dict:
    """债务统计：方向/状态汇总与逾期情况。"""
    rows = db.scalars(
        select(FinanceDebt).where(FinanceDebt.user_id == user_id)
    ).all()

    total = len(rows)
    # 统计金额统一截断到 2 位小数，避免浮点累加后出现 3 位以上或被四舍五入
    borrow_total = _t2(sum((r.amount or 0) for r in rows if r.direction == "borrow"))
    lend_total = _t2(sum((r.amount or 0) for r in rows if r.direction == "lend"))
    outstanding = _t2(
        sum(
            (r.remaining if r.remaining is not None else r.amount)
            for r in rows
            if r.status == "active"
        )
    )
    active = len([r for r in rows if r.status == "active"])
    settled = len([r for r in rows if r.status == "settled"])
    overdue = [
        r
        for r in rows
        if r.status == "active" and r.due_date and r.due_date < date.today()
    ]

    return {
        "total": total,
        "active": active,
        "settled": settled,
        "borrow_total": borrow_total,
        "lend_total": lend_total,
        "outstanding": outstanding,
        "overdue": len(overdue),
        "by_direction": [
            {"direction": "lend", "label": "借出", "amount": lend_total},
            {"direction": "borrow", "label": "借入", "amount": borrow_total},
        ],
        "by_status": [
            {"status": "active", "label": "进行中", "count": active},
            {"status": "settled", "label": "已结清", "count": settled},
        ],
        "overdue_list": [
            {
                "name": r.name,
                "counterparty": r.counterparty,
                "direction": r.direction,
                "remaining": _t2(r.remaining if r.remaining is not None else r.amount),
                "due_date": r.due_date,
            }
            for r in sorted(overdue, key=lambda x: x.due_date or date.today())
        ],
    }


@router.get("/finance/debts/loan-sync")
def loan_sync(
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
) -> dict:
    """网贷平台的欠款汇总（只读同步，来源为网贷借还模块）。"""
    platforms = db.scalars(
        select(FinanceLoanPlatform)
        .where(FinanceLoanPlatform.user_id == user.id)
        .order_by(FinanceLoanPlatform.id)
    ).all()
    detail = []
    total_remaining = 0.0
    for p in platforms:
        bills = db.scalars(
            select(FinanceLoanBill).where(
                FinanceLoanBill.platform_id == p.id,
                FinanceLoanBill.user_id == user.id,
            )
        ).all()
        remaining = _t2(sum(b.amount - b.paid_amount for b in bills))
        total_remaining += remaining
        detail.append(
            {
                "platform_id": p.id,
                "name": p.name,
                "remaining": remaining,
                "bill_count": sum(
                    1 for b in bills if b.amount - b.paid_amount > 0
                ),
            }
        )
    detail.sort(key=lambda x: -x["remaining"])
    return {
        "total_remaining": _t2(total_remaining),
        "platform_count": len(detail),
        "platforms": detail,
    }


@router.post("/finance/debts/{item_id}/repay")
def repay_debt(
    item_id: int,
    payload: DebtRepayPayload,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """债务还款：借入方向还钱减免，借出方向收款冲减；剩余归零自动结清，并记录还款明细。

    金额语义（与「账单管理 · 网贷还款」不同：网贷落库 amount=实付，写入接口收 payable=应付）：
        amount   = 本次还款总额（含利息、含优惠），即本次实际清账的总金额
        interest = 其中利息金额（只还利息时 = amount），不冲减本金，仅累加到债务的已付利息
        discount = 其中优惠金额（减免、抵扣券），实付 = amount - discount
        principal= 冲减本金的部分 = amount - interest
        remaining 减少 principal（剩余本金）

    例：借款 100，本次还 50，其中 20 是利息、10 元优惠 → 实付 40，本金减少 30，剩余 70。
    只还利息：amount = interest = 20 → 本金不变，剩余仍为 100。
    """
    debt = db.get(FinanceDebt, item_id)
    if not debt or debt.user_id != user.id:
        raise HTTPException(status_code=404, detail="债务记录不存在")
    if debt.status == "settled":
        raise HTTPException(status_code=400, detail="该债务已结清，无需还款")
    # 金额一律截断到 2 位（不四舍五入），避免多算 0.01
    amount = _t2(payload.amount)  # 本次还款总额
    interest = _t2(payload.interest or 0)  # 其中利息
    discount = _t2(payload.discount or 0)  # 其中优惠
    if interest < 0:
        raise HTTPException(status_code=400, detail="利息金额不能为负")
    if interest > amount + 1e-6:
        raise HTTPException(status_code=400, detail="利息金额不能大于还款金额")
    if discount < 0:
        raise HTTPException(status_code=400, detail="优惠金额不能为负")
    if discount > amount + 1e-6:
        raise HTTPException(status_code=400, detail="优惠金额不能大于还款金额")
    principal = _t2(amount - interest)  # 冲减本金的部分
    current = _t2(debt.remaining if debt.remaining is not None else debt.amount)
    if principal > current + 1e-6:
        raise HTTPException(
            status_code=400,
            detail=f"本次可冲减本金 {principal:.2f} 不能超过剩余本金 {current:.2f}",
        )
    debt.remaining = _t2(current - principal)
    if debt.remaining <= 1e-6:
        debt.remaining = 0
        debt.status = "settled"
    # 利息单独累计（不冲本金），供列表「利息」列展示
    debt.interest_total = _t2((debt.interest_total or 0) + interest)
    db.add(
        FinanceDebtPayment(
            user_id=user.id,
            debt_id=item_id,
            repay_date=payload.repay_date,
            amount=amount,
            interest=interest,
            discount=discount,
            note=payload.note,
        )
    )
    db.commit()
    return {
        "id": debt.id,
        "name": debt.name,
        "direction": debt.direction,
        "remaining": debt.remaining,
        "status": debt.status,
        "repay": payload.repay_date,
        "amount": amount,
        "interest": interest,
        "principal": principal,
        "discount": discount,
        "actual": _t2(amount - discount),
    }


@router.get("/finance/debts/{item_id}/payments")
def list_debt_payments(
    item_id: int,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
) -> list[dict]:
    """查询某笔借贷的还款/收款明细（新在前）。"""
    debt = db.get(FinanceDebt, item_id)
    if not debt or debt.user_id != user.id:
        raise HTTPException(status_code=404, detail="债务记录不存在")
    rows = db.scalars(
        select(FinanceDebtPayment)
        .where(FinanceDebtPayment.debt_id == item_id)
        .order_by(FinanceDebtPayment.repay_date.desc(), FinanceDebtPayment.id.desc())
    ).all()
    return [
        {
            "id": r.id,
            "debt_id": r.debt_id,
            "repay_date": r.repay_date,
            "amount": _t2(r.amount),  # 本次还款总额
            "interest": _t2(r.interest or 0),  # 其中利息（不冲本金）
            "discount": _t2(r.discount or 0),  # 其中优惠金额
            "actual": _t2((r.amount or 0) - (r.discount or 0)),  # 实付（派生）
            "note": r.note,
        }
        for r in rows
    ]


@router.patch("/finance/debts/{item_id}/payments/{payment_id}")
def update_debt_payment(
    item_id: int,
    payment_id: int,
    payload: DebtRepayPayload,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """修改一笔还款明细：更新日期、金额（还款额/利息/优惠）、备注，并重新同步债务剩余金额。

    金额语义与还款一致：本金冲减 = amount - interest，剩余减少该值；discount 为其中优惠，
    实付 = amount - discount；利息变动会同步回滚/累加到债务的已付利息。
    """
    debt = db.get(FinanceDebt, item_id)
    if not debt or debt.user_id != user.id:
        raise HTTPException(status_code=404, detail="债务记录不存在")
    payment = db.get(FinanceDebtPayment, payment_id)
    if not payment or payment.debt_id != item_id or payment.user_id != user.id:
        raise HTTPException(status_code=404, detail="还款明细不存在")

    # 先回滚旧的「本金冲减额」，再按新金额重新计算（金额一律截断到 2 位，不四舍五入）
    old_amount = _t2(payment.amount or 0)
    old_interest = _t2(payment.interest or 0)
    old_principal = _t2(old_amount - old_interest)
    amount = _t2(payload.amount)
    interest = _t2(payload.interest or 0)
    discount = _t2(payload.discount or 0)
    if interest < 0:
        raise HTTPException(status_code=400, detail="利息金额不能为负")
    if interest > amount + 1e-6:
        raise HTTPException(status_code=400, detail="利息金额不能大于还款金额")
    if discount < 0:
        raise HTTPException(status_code=400, detail="优惠金额不能为负")
    if discount > amount + 1e-6:
        raise HTTPException(status_code=400, detail="优惠金额不能大于还款金额")
    principal = _t2(amount - interest)
    current = _t2(
        (debt.remaining if debt.remaining is not None else debt.amount) + old_principal
    )
    if principal > current + 1e-6:
        raise HTTPException(
            status_code=400,
            detail=f"本次可冲减本金 {principal:.2f} 不能超过剩余本金 {current:.2f}",
        )

    # 更新还款记录
    payment.repay_date = payload.repay_date
    payment.amount = amount
    payment.interest = interest
    payment.discount = discount
    payment.note = payload.note

    # 更新债务剩余（仅本金部分）
    debt.remaining = _t2(current - principal)
    # 同步已付利息：扣回旧利息、累加新利息
    debt.interest_total = _t2(
        max(0.0, (debt.interest_total or 0) - old_interest + interest)
    )
    if debt.remaining <= 1e-6:
        debt.remaining = 0
        debt.status = "settled"
    elif debt.remaining > 1e-6 and debt.status == "settled":
        debt.status = "active"

    db.commit()
    return {
        "id": debt.id,
        "remaining": debt.remaining,
        "status": debt.status,
        "amount": amount,
        "interest": interest,
        "principal": principal,
        "discount": discount,
        "actual": _t2(amount - discount),
    }


@router.delete("/finance/debts/{item_id}/payments/{payment_id}")
def delete_debt_payment(
    item_id: int,
    payment_id: int,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """删除一笔还款明细，并回滚对应债务的剩余金额（结清则恢复为进行中）。"""
    debt = db.get(FinanceDebt, item_id)
    if not debt or debt.user_id != user.id:
        raise HTTPException(status_code=404, detail="债务记录不存在")
    payment = db.get(FinanceDebtPayment, payment_id)
    if not payment or payment.debt_id != item_id or payment.user_id != user.id:
        raise HTTPException(status_code=404, detail="还款明细不存在")
    # 只回滚本金部分（利息不冲减本金），同时扣回已付利息
    principal = _t2((payment.amount or 0) - (payment.interest or 0))
    rest = _t2(
        (debt.remaining if debt.remaining is not None else debt.amount) + principal
    )
    # 回滚不得超过本金总额
    debt.remaining = _t2(min(rest, debt.amount))
    debt.interest_total = _t2(
        max(0.0, (debt.interest_total or 0) - (payment.interest or 0))
    )
    if debt.remaining > 1e-6 and debt.status == "settled":
        debt.status = "active"
    db.delete(payment)
    db.commit()
    return {"id": debt.id, "remaining": debt.remaining, "status": debt.status}


def _recalc_debt_after_amount_change(db: Session, debt: FinanceDebt) -> None:
    """本金变更后按该债务的全部还款明细重算剩余与状态。

    口径与 `POST /finance/debts/{item_id}/repay` 完全一致：
    `FinanceDebtPayment.amount` 是「本次还款总额（含利息、含优惠）」，`interest` 是其中利息部分（不冲本金），
    因此已还本金合计取 Σ (payments.amount − payments.interest)；
    `remaining = amount − Σ 已还本金`，≤1e-6 归零并置为 settled。
    """
    paid = db.scalar(
        select(
            func.coalesce(
                func.sum(
                    func.coalesce(FinanceDebtPayment.amount, 0)
                    - func.coalesce(FinanceDebtPayment.interest, 0)
                ),
                0,
            )
        ).where(
            FinanceDebtPayment.debt_id == debt.id,
            FinanceDebtPayment.user_id == debt.user_id,
        )
    ) or 0
    remaining = _t2(float(debt.amount or 0) - float(paid))
    if remaining <= 1e-6:
        debt.remaining = 0
        debt.status = "settled"
    else:
        debt.remaining = remaining
        debt.status = "active"


def _debt_on_update(db: Session, obj, data: dict, before: dict) -> None:
    """仅当本次 PUT 真的修改了本金 amount 时才联动重算剩余与状态。

    改对方、备注、日期、手工剩余等字段不触发重算，避免覆盖用户手工维护的金额。
    """
    if "amount" not in data:
        return
    old_amount = before.get("amount")
    if old_amount is not None and float(obj.amount or 0) == float(old_amount or 0):
        return
    _recalc_debt_after_amount_change(db, obj)


router.include_router(
    crud_router(
        prefix="/finance/debts",
        tag="finance-debts",
        model=FinanceDebt,
        create_schema=DebtCreate,
        read_schema=DebtRead,
        order_by=FinanceDebt.debt_date,
        date_column="debt_date",
        stats_func=_debt_stats,
        on_update=_debt_on_update,
    )
)