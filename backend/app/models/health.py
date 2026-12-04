from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Double,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UserOwned


def _now():
    """应用层当前时间，作为时间戳默认值兜底。"""
    return datetime.now()


class TimestampMixin:
    """公共时间戳字段。

    server_default 仅影响建表 DDL；对 create_all 之前已建好、缺少默认值的存量表，
    依赖 Python 端的 default 兜底，确保新增记录一定写入时间戳，避免响应校验报 500。
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        default=_now,
    )


class HealthVitalsSleep(TimestampMixin, UserOwned, Base):
    """睡眠体征：每日生命体征与睡眠质量记录。"""

    __tablename__ = "health_vitals_sleep"
    __table_args__ = (
        UniqueConstraint("user_id", "record_date", name="uq_vitals_user_date"),
        Index("ix_vitals_user_date", "user_id", "record_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    blood_pressure_high: Mapped[int | None] = mapped_column(Integer)  # 高压
    blood_pressure_low: Mapped[int | None] = mapped_column(Integer)  # 低压
    heart_rate: Mapped[int | None] = mapped_column(Integer)  # 心率
    blood_oxygen: Mapped[float | None] = mapped_column(Double)  # 血氧饱和度 %
    blood_glucose: Mapped[float | None] = mapped_column(Double)  # 血糖 mmol/L
    body_temp: Mapped[float | None] = mapped_column(Double)  # 体温 ℃
    bedtime: Mapped[time | None] = mapped_column(Time)  # 睡觉时间
    wake_time: Mapped[time | None] = mapped_column(Time)  # 起床时间
    sleep_duration_min: Mapped[int | None] = mapped_column(Integer)  # 总睡眠(分钟) 由 bedtime/wake_time 自动计算
    deep_sleep_min: Mapped[int | None] = mapped_column(Integer)  # 深睡(分钟)
    light_sleep_min: Mapped[int | None] = mapped_column(Integer)  # 浅睡(分钟)
    wake_count: Mapped[int | None] = mapped_column(Integer)  # 醒来次数
    sleep_quality: Mapped[int | None] = mapped_column(Integer)  # 睡眠质量 1-10
    note: Mapped[str | None] = mapped_column(Text)
    # 手环蓝牙自动采集的心率统计（按天聚合；与手工填写的 heart_rate 独立保存，避免覆盖）
    hr_min: Mapped[int | None] = mapped_column(Integer)  # 当日有效样本最低心率
    hr_max: Mapped[int | None] = mapped_column(Integer)  # 当日有效样本最高心率
    hr_avg: Mapped[float | None] = mapped_column(Double)  # 当日有效样本平均心率
    hr_samples: Mapped[int | None] = mapped_column(Integer)  # 当日有效样本数
    hr_source: Mapped[str | None] = mapped_column(String(16))  # 数据来源 xiaomi/standard
    hr_measured_at: Mapped[datetime | None] = mapped_column(DateTime)  # 最近一次采集时间


class HealthFitness(TimestampMixin, UserOwned, Base):
    """健身运动：运动(热量消耗)记录。"""

    __tablename__ = "health_fitness"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    exercise_type: Mapped[str] = mapped_column(String(32))  # 运动类型
    duration_min: Mapped[int] = mapped_column(Integer)  # 时长(分钟)
    calories: Mapped[float | None] = mapped_column(Double)  # 消耗千卡(按MET自动推算)
    distance_km: Mapped[float | None] = mapped_column(Double)  # 距离 km
    note: Mapped[str | None] = mapped_column(Text)


class HealthDiet(TimestampMixin, UserOwned, Base):
    """饮食记录：三餐与加餐营养摄入。"""

    __tablename__ = "health_diet"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    meal_type: Mapped[str] = mapped_column(String(16))  # breakfast/lunch/dinner/snack
    food_name: Mapped[str] = mapped_column(String(64))  # 食物名称
    weight_g: Mapped[float] = mapped_column(Double)  # 重量(克)
    calories: Mapped[float] = mapped_column(Double)  # 热量(千卡)
    protein: Mapped[float | None] = mapped_column(Double)  # 蛋白质(g)
    carbs: Mapped[float | None] = mapped_column(Double)  # 碳水(g)
    fat: Mapped[float | None] = mapped_column(Double)  # 脂肪(g)
    note: Mapped[str | None] = mapped_column(Text)


class HealthBody(TimestampMixin, UserOwned, Base):
    """体重记录：身体成分与身材参数。"""

    __tablename__ = "health_body"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    gender: Mapped[str | None] = mapped_column(String(8))  # male/female
    height_cm: Mapped[float | None] = mapped_column(Double)  # 身高 cm
    weight_kg: Mapped[float | None] = mapped_column(Double)  # 体重 kg
    bmi: Mapped[float | None] = mapped_column(Double)  # BMI(自动计算)
    body_fat_percent: Mapped[float | None] = mapped_column(Double)  # 体脂率 %
    fat_mass_kg: Mapped[float | None] = mapped_column(Double)  # 脂肪量 kg
    visceral_fat: Mapped[float | None] = mapped_column(Double)  # 内脏脂肪等级
    subcutaneous_fat_percent: Mapped[float | None] = mapped_column(Double)  # 皮下脂肪率 %
    subcutaneous_fat_kg: Mapped[float | None] = mapped_column(Double)  # 皮下脂肪量 kg
    muscle_percent: Mapped[float | None] = mapped_column(Double)  # 肌肉率 %
    muscle_kg: Mapped[float | None] = mapped_column(Double)  # 肌肉量 kg
    skeletal_muscle_percent: Mapped[float | None] = mapped_column(Double)  # 骨骼肌率 %
    skeletal_muscle_kg: Mapped[float | None] = mapped_column(Double)  # 骨骼肌量 kg
    water_percent: Mapped[float | None] = mapped_column(Double)  # 水分率 %
    water_kg: Mapped[float | None] = mapped_column(Double)  # 水分量 kg
    protein_percent: Mapped[float | None] = mapped_column(Double)  # 蛋白质占比 %
    protein_kg: Mapped[float | None] = mapped_column(Double)  # 蛋白质含量 kg
    bone_percent: Mapped[float | None] = mapped_column(Double)  # 骨量占比 %
    bone_kg: Mapped[float | None] = mapped_column(Double)  # 骨量 kg
    foot_length_cm: Mapped[float | None] = mapped_column(Double)  # 足长 cm
    hip_circumference_cm: Mapped[float | None] = mapped_column(Double)  # 臀围 cm
    waist_circumference_cm: Mapped[float | None] = mapped_column(Double)  # 腰围 cm
    chest_circumference_cm: Mapped[float | None] = mapped_column(Double)  # 胸围 cm
    neck_circumference_cm: Mapped[float | None] = mapped_column(Double)  # 颈围 cm
    note: Mapped[str | None] = mapped_column(Text)


class HealthSteps(TimestampMixin, UserOwned, Base):
    """步数统计：按时间段录入每日步数。"""

    __tablename__ = "health_steps"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "record_date", "period", name="uq_steps_user_date_period"
        ),
        Index("ix_health_steps_user_date", "user_id", "record_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    period: Mapped[str] = mapped_column(String(8), default="full", index=True)  # 时间段(full 代表全天/0点)
    steps: Mapped[int] = mapped_column(Integer)  # 步数
    stride_cm: Mapped[float | None] = mapped_column(Double)  # 录入时的每步步幅 cm
    distance_km: Mapped[float | None] = mapped_column(Double)  # 由步幅自动计算
    calories: Mapped[float | None] = mapped_column(Double)


class HealthStepSetting(TimestampMixin, UserOwned, Base):
    """步数设置：每步步幅（固定单行 id=1）。"""

    __tablename__ = "health_step_setting"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stride_cm: Mapped[float] = mapped_column(Double, default=70.0)  # 每步步幅 cm


class HealthCheckupTemplate(TimestampMixin, UserOwned, Base):
    """体检指标标准模板。"""

    __tablename__ = "health_checkup_template"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_name: Mapped[str] = mapped_column(String(64), index=True)  # 指标名
    category: Mapped[str | None] = mapped_column(String(32))  # 类别
    unit: Mapped[str | None] = mapped_column(String(32))  # 单位
    ref_low: Mapped[float | None] = mapped_column(Double)  # 参考下限
    ref_high: Mapped[float | None] = mapped_column(Double)  # 参考上限


class HealthCheckup(TimestampMixin, UserOwned, Base):
    """体检指标：各项体检数据。"""

    __tablename__ = "health_checkup"
    __table_args__ = (
        Index("ix_checkup_user_date", "user_id", "check_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    check_date: Mapped[date] = mapped_column(Date, index=True)
    template_id: Mapped[int | None] = mapped_column(Integer)  # 关联模板
    item_name: Mapped[str] = mapped_column(String(64), index=True)  # 指标名
    value: Mapped[float | None] = mapped_column(Double)  # 数值
    unit: Mapped[str | None] = mapped_column(String(32))  # 单位
    ref_low: Mapped[float | None] = mapped_column(Double)  # 参考下限
    ref_high: Mapped[float | None] = mapped_column(Double)  # 参考上限
    reference_range: Mapped[str | None] = mapped_column(String(128))  # 参考范围(展示文本)
    result: Mapped[str | None] = mapped_column(String(16))  # normal/high/low
    note: Mapped[str | None] = mapped_column(Text)


class HealthCheckupPanel(TimestampMixin, UserOwned, Base):
    """体检组合模板（套餐/检查组）：一个组合包含多个体检指标。"""

    __tablename__ = "health_checkup_panel"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    panel_name: Mapped[str] = mapped_column(String(64), index=True)  # 组合名
    note: Mapped[str | None] = mapped_column(String(255))  # 说明


class HealthCheckupPanelItem(TimestampMixin, UserOwned, Base):
    """体检组合模板明细：组合内每一项指标定义。"""

    __tablename__ = "health_checkup_panel_item"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    panel_id: Mapped[int] = mapped_column(Integer, index=True)  # 所属组合
    item_name: Mapped[str] = mapped_column(String(64))  # 指标名
    unit: Mapped[str | None] = mapped_column(String(32))  # 单位
    ref_low: Mapped[float | None] = mapped_column(Double)  # 参考下限
    ref_high: Mapped[float | None] = mapped_column(Double)  # 参考上限
    reference_range: Mapped[str | None] = mapped_column(String(128))  # 参考范围(展示文本)


class HealthReport(TimestampMixin, UserOwned, Base):
    """健康报告：汇总报告。"""

    __tablename__ = "health_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_date: Mapped[date] = mapped_column(Date, index=True)
    title: Mapped[str] = mapped_column(String(128))
    summary: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str | None] = mapped_column(Text)


class HealthMedication(TimestampMixin, UserOwned, Base):
    """用药跟踪：每日按早/午/晚记录用药（同一药品同一天一行，剂量按粒计）。"""

    __tablename__ = "health_medication"
    __table_args__ = (
        Index("ix_medication_user_date", "user_id", "record_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    medicine_name: Mapped[str] = mapped_column(String(64), index=True)
    dose_breakfast: Mapped[int] = mapped_column(Integer, default=0)  # 早餐剂量(粒)
    dose_lunch: Mapped[int] = mapped_column(Integer, default=0)  # 午餐剂量(粒)
    dose_dinner: Mapped[int] = mapped_column(Integer, default=0)  # 晚餐剂量(粒)
    taken_breakfast: Mapped[bool] = mapped_column(Boolean, default=False)  # 早餐是否已服
    taken_lunch: Mapped[bool] = mapped_column(Boolean, default=False)  # 午餐是否已服
    taken_dinner: Mapped[bool] = mapped_column(Boolean, default=False)  # 晚餐是否已服
    frequency: Mapped[str | None] = mapped_column(String(64))  # 频次
    note: Mapped[str | None] = mapped_column(Text)


class HealthMedPurchase(TimestampMixin, UserOwned, Base):
    """用药跟踪：购药记录（按粒累计库存）。"""

    __tablename__ = "health_med_purchase"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    buy_date: Mapped[date] = mapped_column(Date, index=True)
    medicine_name: Mapped[str] = mapped_column(String(64), index=True)
    channel: Mapped[str | None] = mapped_column(String(64))  # 购买渠道
    unit: Mapped[str | None] = mapped_column(String(32))  # 单位(盒/瓶)
    quantity: Mapped[float] = mapped_column(Double)  # 数量(盒/瓶)
    pills_per_unit: Mapped[float | None] = mapped_column(Double)  # 每盒/瓶粒数
    unit_price: Mapped[float] = mapped_column(Double)  # 单价
    total_price: Mapped[float | None] = mapped_column(Double)  # 总价
    note: Mapped[str | None] = mapped_column(Text)


class HealthMedStock(TimestampMixin, UserOwned, Base):
    """用药跟踪：药品库存与低库存阈值。"""

    __tablename__ = "health_med_stock"
    __table_args__ = (
        UniqueConstraint("user_id", "medicine_name", name="uq_medstock_user_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    medicine_name: Mapped[str] = mapped_column(String(64), index=True)
    stock_qty: Mapped[float] = mapped_column(Double)  # 当前库存
    threshold: Mapped[float | None] = mapped_column(Double)  # 低库存阈值
    unit: Mapped[str | None] = mapped_column(String(32))  # 单位
