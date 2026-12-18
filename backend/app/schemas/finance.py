from datetime import date, datetime, time
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

T = TypeVar("T")


class ORMRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class ShoppingPlatformCreate(BaseModel):
    name: str


class ShoppingPlatformRead(ShoppingPlatformCreate, ORMRead):
    pass


class ShoppingLedgerCreate(BaseModel):
    name: str


class ShoppingLedgerRead(ShoppingLedgerCreate, ORMRead):
    pass


class ShoppingCreate(BaseModel):
    record_date: date
    platform_id: int | None = None
    product_name: str
    spec: str | None = None
    total_price: float = Field(ge=0)
    unit_price: float | None = Field(None, ge=0)
    order_no: str | None = None
    ledger_id: int | None = None
    category_id: int | None = None
    note: str | None = None


class ShoppingRead(ShoppingCreate, ORMRead):
    pass


class ShoppingCategoryCreate(BaseModel):
    name: str
    keywords: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    priority: int = 0
    is_fallback: bool = False


class ShoppingCategoryRead(ShoppingCategoryCreate, ORMRead):
    pass


class TravelLedgerCreate(BaseModel):
    name: str
    start_date: date | None = None
    end_date: date | None = None
    note: str | None = None


class TravelLedgerRead(TravelLedgerCreate, ORMRead):
    pass


class TravelPaymentChannelCreate(BaseModel):
    name: str


class TravelPaymentChannelRead(TravelPaymentChannelCreate, ORMRead):
    pass


class TravelDetailCreate(BaseModel):
    ledger_id: int | None = None
    detail_date: date
    begin_time: time | None = None
    end_time: time | None = None
    category: str
    item: str
    original_price: float = Field(ge=0)
    discount: float = Field(default=0, ge=0)
    actual_price: float | None = Field(None, ge=0)
    transport_info: str | None = None
    payment_method: str | None = None
    note: str | None = None


class TravelDetailRead(TravelDetailCreate, ORMRead):
    pass


class HousingCreate(BaseModel):
    name: str
    short_name: str | None = None
    channel: str | None = None
    orientation: str | None = None
    move_in_date: date
    move_out_date: date | None = None
    rent_term: str = Field("monthly", pattern="^(monthly|quarterly|one_time)$")
    actual_monthly_rent: float = Field(ge=0)
    deposit: float | None = Field(None, ge=0)
    deposit_refunded: float | None = Field(None, ge=0)  # 已退/已扣押金
    deposit_refund_channel: str | None = None  # 退还渠道（退到哪 / 扣押说明）
    agent_fee: float | None = Field(None, ge=0)
    clean_fee: float | None = Field(None, ge=0)
    service_fee: float | None = Field(None, ge=0)
    laundry_fee: float | None = Field(None, ge=0)
    note: str | None = None


class HousingRead(HousingCreate, ORMRead):
    pass


class RentChannelCreate(BaseModel):
    name: str


class RentChannelRead(RentChannelCreate, ORMRead):
    pass


class RentTermCreate(BaseModel):
    """新增一期：支持手动按合同录入金额/到期日/是否已交。"""
    housing_id: int
    amount: float = Field(ge=0)
    due_date: date
    paid: bool = False


class RentTermRead(RentTermCreate, ORMRead):
    term_no: int


# 移动端（Flutter）历史上用英文枚举写 fee_type（water/electricity/gas/property/broadband/other），
# 网页端用中文（水费/电费/燃气费/物业/宽带/其他）。两套写法并存会让按类型分列的统计
# 取不到值（列显示空白、合计却含金额），编辑弹窗也会露出原始英文值。
# 后端统一归一成中文。
_FEE_TYPE_ALIASES = {
    "water": "水费",
    "electricity": "电费",
    "gas": "燃气费",
    "property": "物业",
    "broadband": "宽带",
    "other": "其他",
}


class UtilityCreate(BaseModel):
    housing_id: int | None = None
    bill_month: date
    fee_type: str
    amount: float = Field(ge=0)
    due_date: date | None = None
    paid: bool = False
    note: str | None = None

    @field_validator("fee_type")
    @classmethod
    def _normalize_fee_type(cls, v: str) -> str:
        """把英文枚举（移动端写法）归一成中文，中文值原样保留。"""
        s = (v or "").strip()
        return _FEE_TYPE_ALIASES.get(s.lower(), s)


class UtilityRead(UtilityCreate, ORMRead):
    pass


class SubscriptionCreate(BaseModel):
    name: str
    plan_name: str | None = None
    category: str
    billing_cycle: str = Field("month", pattern="^(month|quarter|year)$")
    amount: float = Field(ge=0)
    start_date: date
    end_date: date | None = None
    auto_renew: bool = False
    status: str = Field("active", pattern="^(active|expired|cancelled)$")
    note: str | None = None


class SubscriptionRead(SubscriptionCreate, ORMRead):
    pass


class SubscriptionCategoryCreate(BaseModel):
    name: str


class SubscriptionCategoryRead(SubscriptionCategoryCreate, ORMRead):
    pass


class LoanPlatformCreate(BaseModel):
    name: str
    bill_day: int | None = Field(None, ge=1, le=31)
    due_day: int | None = Field(None, ge=1, le=31)
    credit_limit: float | None = Field(None, ge=0)
    # 容时服务：到期后顺延天数、是否自动生效（免申请）、最终截止时刻（0 表示当天结束）
    grace_days: int = Field(3, ge=0, le=15)
    grace_auto: bool = False
    grace_hour: int = Field(0, ge=0, le=23)
    # 违约金：超过最终还款日后的每日费率（单位 %/天，如 0.05 表示每日 0.05%）
    penalty_rate: float = Field(0, ge=0, le=5)
    note: str | None = None


class LoanPlatformRead(LoanPlatformCreate, ORMRead):
    # 响应侧放宽：历史平台配置可能超出当前表单上限（天数为 0 或 >31、容时 >15 天等），
    # 复用请求侧约束会让整页响应 500；请求侧约束保持不变
    bill_day: int | None = Field(None, ge=0)
    due_day: int | None = Field(None, ge=0)
    grace_days: int = Field(3, ge=0)
    grace_hour: int = Field(0, ge=0)
    penalty_rate: float = Field(0, ge=0)


class LoanBillCreate(BaseModel):
    platform_id: int | None = None
    bill_month: date
    due_date: date | None = None
    amount: float = Field(ge=0)
    interest: float | None = Field(None, ge=0)
    paid_amount: float = Field(default=0, ge=0)
    status: str = Field("pending", pattern="^(pending|partial|cleared)$")
    # 是否已申请容时服务（固定顺延 3 天，按账单周期单独申请）
    grace_applied: bool = False
    note: str | None = None


class LoanBillRead(LoanBillCreate, ORMRead):
    # 响应侧放宽：历史账单存在 overdue 等旧状态取值，不应让整页响应 500；请求侧保持不变
    status: str = "pending"


class RepaymentCreate(BaseModel):
    bill_id: int | None = None
    repay_date: date
    # 新口径：只收「本次应付（含优惠）」与「优惠」，实付由后端推导落库，避免客户端自算口径漂移
    payable: float | None = Field(None, gt=0)
    # 旧口径兼容：1.0.0 及更早的客户端只传 amount（含义是实付），
    # 收到时按 payable = amount + discount 还原本次应付，再走同一套推导与校验。
    amount: float | None = Field(None, ge=0)
    discount: float | None = Field(None, ge=0)
    method: str | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _resolve_payable(self) -> "RepaymentCreate":
        """统一出「本次应付」：新客户端传 payable，旧客户端传 amount + discount。

        Raises:
            ValueError: 两者都没传，或旧口径下 amount 为 0。
        """
        if self.payable is None:
            if self.amount is None:
                raise ValueError("payable 必填（本次应付）")
            legacy_payable = round(self.amount + (self.discount or 0), 2)
            if legacy_payable <= 0:
                raise ValueError("payable 必须大于 0")
            self.payable = legacy_payable
        return self


class RepaymentRead(ORMRead):
    bill_id: int | None = None
    repay_date: date
    # 响应侧放宽：历史存在 0 元还款记录，gt=0 会让整页响应 500
    amount: float = Field(ge=0)  # 实付（落库值）
    payable: float = Field(ge=0)  # 本次应付 = 实付 + 优惠
    discount: float | None = Field(None, ge=0)
    method: str | None = None
    note: str | None = None


class PlanCreate(BaseModel):
    plan_date: date
    plan_type: str
    title: str
    target_amount: float | None = Field(None, ge=0)
    saved_amount: float | None = Field(None, ge=0)
    status: str = Field("active", pattern="^(active|done|abandoned)$")
    note: str | None = None


class PlanRead(PlanCreate, ORMRead):
    # 响应侧放宽：历史计划存在 paused 等旧状态取值，不应让整页响应 500；请求侧保持不变
    status: str = "active"


class DebtCreate(BaseModel):
    debt_date: date
    name: str
    direction: str = Field(pattern="^(lend|borrow)$")
    counterparty: str | None = None
    amount: float = Field(ge=0)
    remaining: float | None = Field(None, ge=0)
    interest_rate: float | None = Field(None, ge=0)
    interest_total: float | None = Field(None, ge=0)  # 累计应付/已付利息总额
    channel: str | None = Field(None, max_length=16)  # 途径：现金/银行转账/微信/支付宝/其他
    due_date: date | None = None
    status: str = Field("active", pattern="^(active|settled)$")
    note: str | None = None


class DebtRead(DebtCreate, ORMRead):
    # 响应侧放宽：历史借贷存在 other 方向、超长渠道名与旧状态取值，
    # 复用请求侧 pattern/max_length 会让整页响应 500；请求侧约束保持不变
    direction: str
    channel: str | None = None
    status: str = "active"


class DebtPaymentCreate(BaseModel):
    repay_date: date
    amount: float = Field(gt=0)  # 本次还款总额（含利息、含优惠）
    interest: float | None = Field(0, ge=0)  # 其中利息（不冲减本金，仅累计利息）
    discount: float | None = Field(0, ge=0)  # 其中优惠金额（实付 = 还款金额 - 优惠）
    note: str | None = None


class DebtPaymentRead(DebtPaymentCreate, ORMRead):
    # 响应侧放宽：历史清账存在 0 元还款记录，gt=0 会让整页响应 500；请求侧保持不变
    amount: float = Field(ge=0)
    debt_id: int


class InvestmentCreate(BaseModel):
    platform: str
    account: str | None = None
    category: str
    pnl: float
    note: str | None = None


class InvestmentRead(InvestmentCreate, ORMRead):
    pass


class MemoCreate(BaseModel):
    title: str
    content: str | None = None
    memo_date: date | None = None


class MemoRead(MemoCreate, ORMRead):
    pass


class CurrencyCreate(BaseModel):
    currency: str
    name: str | None = None
    rate_to_cny: float = Field(gt=0)
    symbol: str | None = None


class CurrencyRead(CurrencyCreate, ORMRead):
    # 响应侧放宽：历史汇率可能为 0（未维护/占位），gt=0 会让整页响应 500；请求侧保持不变
    rate_to_cny: float = Field(ge=0)


class DebtRepayPayload(BaseModel):
    repay_date: date
    amount: float = Field(gt=0)  # 本次还款总额（含利息、含优惠）
    interest: float | None = Field(0, ge=0)  # 其中利息（不冲减本金，仅累计利息）
    discount: float | None = Field(0, ge=0)  # 其中优惠金额（实付 = 还款金额 - 优惠）
    note: str | None = None


class PageOut(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
