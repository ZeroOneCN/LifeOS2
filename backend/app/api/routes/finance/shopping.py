import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.crud import crud_router
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    FinanceShoppingCategory,
    FinanceShoppingLedger,
    FinanceShoppingPlatform,
    FinanceShoppingRecord,
    UserProfile,
)
from app.schemas.finance import (
    ShoppingCategoryCreate,
    ShoppingCategoryRead,
    ShoppingCreate,
    ShoppingLedgerCreate,
    ShoppingLedgerRead,
    ShoppingPlatformCreate,
    ShoppingPlatformRead,
    ShoppingRead,
)
from app.schemas.health import PageOut
from app.services.shopping_classifier import classify_for_user

# 平台 / 账本：标准 CRUD
platforms_router = crud_router(
    prefix="/finance/shopping/platforms",
    tag="finance-shopping-platforms",
    model=FinanceShoppingPlatform,
    create_schema=ShoppingPlatformCreate,
    read_schema=ShoppingPlatformRead,
    order_by=FinanceShoppingPlatform.id,
)

ledgers_router = crud_router(
    prefix="/finance/shopping/ledgers",
    tag="finance-shopping-ledgers",
    model=FinanceShoppingLedger,
    create_schema=ShoppingLedgerCreate,
    read_schema=ShoppingLedgerRead,
    order_by=FinanceShoppingLedger.id,
)


# 分类：自定义路由（keywords/exclude 为 JSON 数组，需在 Text 与 list 之间序列化）
def _cat_to_read(cat: FinanceShoppingCategory) -> dict:
    """将分类模型转为可读 dict（keywords/exclude 解析为 list）。"""
    return {
        "id": cat.id,
        "name": cat.name,
        "keywords": json.loads(cat.keywords) if cat.keywords else [],
        "exclude": json.loads(cat.exclude) if cat.exclude else [],
        "priority": cat.priority,
        "is_fallback": cat.is_fallback,
        "created_at": cat.created_at,
        "updated_at": cat.updated_at,
    }


categories_router = APIRouter(prefix="/finance/shopping/categories", tags=["finance-shopping"])


@categories_router.get("", response_model=list[ShoppingCategoryRead])
def list_categories(
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """列出当前用户全部分类（按优先级倒序、id 升序）。"""
    rows = db.scalars(
        select(FinanceShoppingCategory)
        .where(FinanceShoppingCategory.user_id == user.id)
        .order_by(FinanceShoppingCategory.priority.desc(), FinanceShoppingCategory.id.asc())
    ).all()
    return [_cat_to_read(r) for r in rows]


@categories_router.post("", response_model=ShoppingCategoryRead, status_code=201)
def create_category(
    payload: ShoppingCategoryCreate,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """新增分类。"""
    # 若设为兜底，先取消其他兜底
    if payload.is_fallback:
        db.query(FinanceShoppingCategory).filter(
            FinanceShoppingCategory.user_id == user.id,
            FinanceShoppingCategory.is_fallback.is_(True),
        ).update({"is_fallback": False})
    obj = FinanceShoppingCategory(
        name=payload.name,
        keywords=json.dumps(payload.keywords, ensure_ascii=False),
        exclude=json.dumps(payload.exclude, ensure_ascii=False),
        priority=payload.priority,
        is_fallback=payload.is_fallback,
        user_id=user.id,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return _cat_to_read(obj)


@categories_router.put("/{item_id}", response_model=ShoppingCategoryRead)
def update_category(
    item_id: int,
    payload: ShoppingCategoryCreate,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """更新分类。"""
    obj = db.get(FinanceShoppingCategory, item_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(status_code=404, detail="分类不存在")
    if payload.is_fallback:
        db.query(FinanceShoppingCategory).filter(
            FinanceShoppingCategory.user_id == user.id,
            FinanceShoppingCategory.id != item_id,
            FinanceShoppingCategory.is_fallback.is_(True),
        ).update({"is_fallback": False})
    obj.name = payload.name
    obj.keywords = json.dumps(payload.keywords, ensure_ascii=False)
    obj.exclude = json.dumps(payload.exclude, ensure_ascii=False)
    obj.priority = payload.priority
    obj.is_fallback = payload.is_fallback
    db.commit()
    db.refresh(obj)
    return _cat_to_read(obj)


@categories_router.delete("/{item_id}", status_code=204)
def delete_category(
    item_id: int,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """删除分类（同时将引用该分类的记录 category_id 置空）。"""
    obj = db.get(FinanceShoppingCategory, item_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(status_code=404, detail="分类不存在")
    # 解除记录引用
    db.query(FinanceShoppingRecord).filter(
        FinanceShoppingRecord.user_id == user.id,
        FinanceShoppingRecord.category_id == item_id,
    ).update({"category_id": None})
    db.delete(obj)
    db.commit()
    return None


# 记录：自定义路由（支持账本过滤 / 统计 / 导入）
records_router = APIRouter(prefix="/finance/shopping/records", tags=["finance-shopping"])


@records_router.get("", response_model=PageOut[ShoppingRead])
def list_records(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    start: date | None = None,
    end: date | None = None,
    ledger_id: int | None = None,
    category_id: int | None = None,
    uncategorized: bool = Query(False, description="仅查看未分类记录"),
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    stmt = select(FinanceShoppingRecord).where(FinanceShoppingRecord.user_id == user.id)
    if start:
        stmt = stmt.where(FinanceShoppingRecord.record_date >= start)
    if end:
        stmt = stmt.where(FinanceShoppingRecord.record_date <= end)
    if ledger_id:
        stmt = stmt.where(FinanceShoppingRecord.ledger_id == ledger_id)
    if category_id is not None:
        stmt = stmt.where(FinanceShoppingRecord.category_id == category_id)
    if uncategorized:
        stmt = stmt.where(FinanceShoppingRecord.category_id.is_(None))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(FinanceShoppingRecord.record_date.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PageOut(items=rows, total=total, page=page, page_size=page_size)


@records_router.get("/stats")
def records_stats(
    days: int = Query(90, ge=1, le=3650),
    ledger_id: int | None = None,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
) -> dict:
    """购物统计：消费总额、按平台、按账本、月度趋势。"""
    since = date.today() - timedelta(days=days - 1)
    stmt = select(FinanceShoppingRecord).where(
        FinanceShoppingRecord.user_id == user.id,
        FinanceShoppingRecord.record_date >= since,
    )
    if ledger_id:
        stmt = stmt.where(FinanceShoppingRecord.ledger_id == ledger_id)
    rows = db.scalars(stmt).all()

    total = sum(r.total_price for r in rows)
    monthly: dict[str, float] = defaultdict(float)
    by_platform: dict[int, float] = defaultdict(float)
    by_ledger: dict[int, float] = defaultdict(float)
    by_category: dict[int, float] = defaultdict(float)

    platform_names = {
        p.id: p.name
        for p in db.scalars(
            select(FinanceShoppingPlatform).where(FinanceShoppingPlatform.user_id == user.id)
        ).all()
    }
    ledger_names = {
        l.id: l.name
        for l in db.scalars(
            select(FinanceShoppingLedger).where(FinanceShoppingLedger.user_id == user.id)
        ).all()
    }
    category_names = {
        c.id: c.name
        for c in db.scalars(
            select(FinanceShoppingCategory).where(FinanceShoppingCategory.user_id == user.id)
        ).all()
    }

    for r in rows:
        monthly[r.record_date.strftime("%Y-%m")] += r.total_price
        if r.platform_id:
            by_platform[r.platform_id] += r.total_price
        if r.ledger_id:
            by_ledger[r.ledger_id] += r.total_price
        if r.category_id:
            by_category[r.category_id] += r.total_price

    return {
        "total": round(total, 2),
        "count": len(rows),
        "monthly_trend": [
            {"month": m, "amount": round(a, 2)} for m, a in sorted(monthly.items())
        ],
        "by_platform": [
            {"platform_id": pid, "platform": platform_names.get(pid, "未分类"), "amount": round(a, 2)}
            for pid, a in sorted(by_platform.items(), key=lambda x: -x[1])
        ],
        "by_ledger": [
            {"ledger_id": lid, "ledger": ledger_names.get(lid, "未分类"), "amount": round(a, 2)}
            for lid, a in sorted(by_ledger.items(), key=lambda x: -x[1])
        ],
        "by_category": [
            {"category_id": cid, "category": category_names.get(cid, "未分类"), "amount": round(a, 2)}
            for cid, a in sorted(by_category.items(), key=lambda x: -x[1])
        ],
    }


@records_router.post("", response_model=ShoppingRead, status_code=201)
def create_record(
    payload: ShoppingCreate,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    obj = FinanceShoppingRecord(**payload.model_dump(), user_id=user.id)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@records_router.put("/{item_id}", response_model=ShoppingRead)
def update_record(
    item_id: int,
    payload: ShoppingCreate,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    obj = db.get(FinanceShoppingRecord, item_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(status_code=404, detail="记录不存在")
    for key, value in payload.model_dump().items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@records_router.delete("/{item_id}", status_code=204)
def delete_record(
    item_id: int,
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    obj = db.get(FinanceShoppingRecord, item_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(status_code=404, detail="记录不存在")
    db.delete(obj)
    db.commit()
    return None


import_router = APIRouter(prefix="/finance/shopping", tags=["finance-shopping"])

# 表头别名映射：兼容常见 xlsx 表头（如"名称/价格/购买平台"等）
_FIELD_ALIASES = {
    "record_date": ["日期", "购买日期"],
    "platform_name": ["平台", "购买平台", "商城"],
    "product_name": ["商品名称", "名称", "商品"],
    "spec": ["规格"],
    "total_price": ["总价", "价格", "金额"],
    "unit_price": ["单价"],
    "order_no": ["订单号"],
    "ledger_name": ["账本"],
    "category_name": ["分类", "类别"],
}


def _resolve_name(name: str, cache: dict[str, int], model, attr: str, db: Session, user_id: int) -> int | None:
    """按名称解析 id，未收录则自动创建记录。"""
    if not name:
        return None
    if name not in cache:
        obj = model(**{attr: name}, user_id=user_id)
        db.add(obj)
        db.flush()
        cache[name] = obj.id
    return cache[name]


def _coerce_date(value) -> date:
    """尝试把 Excel 日期（datetime / date / 数字 / 分隔字符串）转成 date。"""
    import re

    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        return date.today()
    # 纯数字：yyyymmdd(8位) 或 yymmdd(6位，如 260902)
    if s.isdigit():
        try:
            if len(s) >= 8:
                return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
            if len(s) == 6:
                return date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))
        except ValueError:
            pass
    # 分隔形式：2026-9-3 / 2026/9/3 / 2026年9月3日
    m = re.match(r"^(\d{4})[-/.年月](\d{1,2})[-/.月日](\d{1,2})", s)
    if m:
        try:
            return date(*(int(x) for x in m.groups()))
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(s).date()
    except ValueError:
        try:
            return date.fromisoformat(s)
        except ValueError:
            return date.today()


def _order_no_key(order_no: str | None) -> str:
    """去重键里使用的订单号：数字型的丢弃。

    Excel 里 19 位订单号常被存成数字单元格，openpyxl 读出来是 float，
    同一单在不同文件里可能变成 3.30888525799402e+18，而库里早先存的是
    3308885257994020000（尾数还会因浮点精度差几位）——字符串永远对不上，
    于是已导入的记录被当成新记录重复入库。
    非数字订单号（如 PO-261210-xxx、260221-0708...）保留，参与去重。
    """
    s = (order_no or "").strip()
    if not s:
        return ""
    if s.isdigit() or "e+" in s.lower():
        return ""
    return s


@import_router.post("/import")
async def import_xlsx(
    file: UploadFile = File(...),
    ledger_id: int | None = Query(None),
    db: Session = Depends(get_db),
    user: UserProfile = Depends(get_current_user),
):
    """导入 xlsx 购物记录。表头：日期/平台/商品名称/规格/总价/单价/订单号/账本。
    文件无账本列时，记录归属传入的 ledger_id（需先选择账本再导入）。"""
    ledger_param = ledger_id
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise HTTPException(status_code=500, detail="服务端缺少 openpyxl 依赖")

    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="仅支持 .xlsx 文件")

    content = await file.read()
    try:
        wb = load_workbook(BytesIO(content), data_only=True, read_only=True)
        ws = wb.active
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"无法解析 Excel 文件：{exc}")

    platform_cache = {
        p.name: p.id
        for p in db.scalars(
            select(FinanceShoppingPlatform).where(FinanceShoppingPlatform.user_id == user.id)
        ).all()
    }
    ledger_cache = {
        l.name: l.id
        for l in db.scalars(
            select(FinanceShoppingLedger).where(FinanceShoppingLedger.user_id == user.id)
        ).all()
    }
    # 分类名 -> id，用于导入时解析 xlsx 中的「分类」列
    category_cache = {
        c.name: c.id
        for c in db.scalars(
            select(FinanceShoppingCategory).where(FinanceShoppingCategory.user_id == user.id)
        ).all()
    }
    # 加载全部分类供自动分类使用
    all_categories = db.scalars(
        select(FinanceShoppingCategory).where(FinanceShoppingCategory.user_id == user.id)
    ).all()
    from app.services.shopping_classifier import classify_product

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {"imported": 0, "skipped": 0}

    header = [str(c).strip() if c is not None else "" for c in rows[0]]
    col_idx: dict[str, int] = {}
    for i, h in enumerate(header):
        if not h:
            continue
        for field, aliases in _FIELD_ALIASES.items():
            if h in aliases and field not in col_idx:
                col_idx[field] = i

    def get(raw, key):
        i = col_idx.get(key)
        if i is None or i >= len(raw):
            return None
        return raw[i]

    # 去重键集合：订单号+日期+商品+总价 的内容指纹。
    # 注意：同一个订单号常对应多行（同订单不同商品分开写），因此不能仅按订单号去重，
    # 否则会把同订单其他商品行误判为重复而跳过。
    # 数字型订单号不进键（见 _order_no_key）：Excel 数字单元格读出来的 float
    # 和已存字符串的尾数不一致，带着它比对必定对不上。
    existing_rows = db.scalars(
        select(FinanceShoppingRecord).where(FinanceShoppingRecord.user_id == user.id)
    ).all()
    existing_keys = {
        (_order_no_key(r.order_no), str(r.record_date), str(r.product_name).strip(), round(r.total_price, 2))
        for r in existing_rows
    }

    records = []
    skipped = 0
    for raw in rows[1:]:
        if raw is None or all(c is None or str(c).strip() == "" for c in raw):
            continue
        rec_date = get(raw, "record_date")
        product = get(raw, "product_name")
        total_cost = get(raw, "total_price")
        if not rec_date or not product or total_cost is None:
            skipped += 1
            continue

        rec_date_d = _coerce_date(rec_date)
        product_s = str(product).strip()
        total_val = round(float(total_cost), 2)
        platform_name = str(get(raw, "platform_name")).strip() if get(raw, "platform_name") else ""
        ledger_name = str(get(raw, "ledger_name")).strip() if get(raw, "ledger_name") else ""
        spec = str(get(raw, "spec")).strip() if get(raw, "spec") else None
        order_no = str(get(raw, "order_no")).strip() if get(raw, "order_no") else None
        unit = get(raw, "unit_price")
        category_name = str(get(raw, "category_name")).strip() if get(raw, "category_name") else ""

        # 去重：按内容指纹命中已有记录则跳过（同一文件内重复也防重）
        key = (_order_no_key(order_no), str(rec_date_d), product_s, total_val)
        if key in existing_keys:
            skipped += 1
            continue
        existing_keys.add(key)

        # 分类：优先使用 xlsx 中的「分类」列；否则按商品名称自动分类
        category_id = None
        if category_name and category_name in category_cache:
            category_id = category_cache[category_name]
        elif all_categories:
            category_id = classify_product(product_s, all_categories)

        records.append(
            FinanceShoppingRecord(
                record_date=rec_date_d,
                platform_id=_resolve_name(platform_name, platform_cache, FinanceShoppingPlatform, "name", db, user.id),
                product_name=product_s,
                spec=spec,
                total_price=total_val,
                unit_price=round(float(unit), 2) if unit is not None else None,
                order_no=order_no,
                ledger_id=_resolve_name(ledger_name, ledger_cache, FinanceShoppingLedger, "name", db, user.id)
                if ledger_name
                else ledger_param,
                category_id=category_id,
                note=None,
                user_id=user.id,
            )
        )

    if records:
        db.add_all(records)
        db.commit()
    return {"imported": len(records), "skipped": skipped}