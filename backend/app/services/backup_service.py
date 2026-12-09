"""数据备份与恢复服务：导出数据为 JSON/SQL，导入 JSON，管理备份文件。"""

import json
import os
import re
import subprocess
import time
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.backup import BackupLog

BACKUP_DIR = Path(__file__).resolve().parent.parent.parent / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

# 在线预览最大读取字节数，超出部分自动截断
MAX_PREVIEW_BYTES = 2 * 1024 * 1024


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def _serialize_value(value: Any) -> Any:
    """将 SQLAlchemy 行值转为 JSON 可序列化类型。"""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, timedelta):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    # 兜底：任何还有 isoformat 的对象（date, time 等）
    if hasattr(value, "isoformat"):
        return str(value)
    # 确保返回值是 JSON 原生类型
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value
    return str(value)


def _parse_db_url() -> dict[str, str]:
    """从 DATABASE_URL 解析 MySQL 连接参数。"""
    url = settings.DATABASE_URL
    # 格式: mysql+pymysql://user:pass@host:port/dbname
    m = re.match(
        r"mysql\+pymysql://([^:]+):([^@]+)@([^:]+):(\d+)/([^?]+)",
        url,
    )
    if not m:
        raise ValueError("DATABASE_URL 格式不支持，仅支持 mysql+pymysql 协议")
    return {
        "user": m.group(1),
        "password": m.group(2),
        "host": m.group(3),
        "port": m.group(4),
        "database": m.group(5),
    }


def _fmt_size(size_bytes: int) -> str:
    """格式化文件大小。"""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f}{unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f}TB"


def _backup_filename(kind: str, suffix: str = ".json") -> str:
    """生成带时间戳的备份文件名。"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{kind}_{ts}{suffix}"


# ---------------------------------------------------------------------------
# 核心导出 / 导入逻辑
# ---------------------------------------------------------------------------

# 数据表中文名映射（唯一数据源）：
# 所有新增的数据表必须在此补充中文映射，否则备份页面会将未映射的表标记为「未配置中文名」，
# 且 tests/test_table_labels.py 会直接失败（遍历 Base.metadata 逐条校验并反查死键）。
TABLE_LABELS: dict[str, str] = {
    "health_vitals_sleep": "睡眠体征",
    "health_fitness": "健身运动",
    "health_diet": "饮食记录",
    "health_body": "身体指标",
    "health_steps": "步数统计",
    "health_step_setting": "步数设置",
    "health_checkup": "体检指标",
    "health_checkup_template": "体检模板",
    "health_checkup_panel": "体检面板",
    "health_checkup_panel_item": "面板项目",
    "health_medication": "用药记录",
    "health_med_purchase": "购药记录",
    "health_med_stock": "药品库存",
    "health_reports": "健康报告",
    "finance_shopping_records": "购物记录",
    "finance_shopping_categories": "购物分类",
    "finance_shopping_platforms": "购物平台",
    "finance_shopping_ledgers": "购物账本",
    "finance_travel_ledgers": "旅行账本",
    "finance_travel_details": "旅行明细",
    "finance_travel_payment_channels": "支付方式",
    "finance_travel_reports": "旅行报告",
    "finance_housing": "住房信息",
    "finance_rent_channels": "租金渠道",
    "finance_rent_terms": "付款期次",
    "finance_utilities": "水电账单",
    "finance_subscriptions": "订阅续费",
    "finance_subscription_categories": "订阅分类",
    "finance_loan_platforms": "借款平台",
    "finance_loan_bills": "借款账单",
    "finance_repayments": "还款记录",
    "finance_planning": "财务规划",
    "finance_debts": "债务管理",
    "finance_debt_payments": "债务还款",
    "finance_investments": "投资记录",
    "finance_memos": "财务备忘",
    "finance_currencies": "货币汇率",
    "finance_reports": "财务报告",
    "lifestyle_items": "物品追踪",
    "lifestyle_phone_cards": "手机号码",
    "lifestyle_phone_recharges": "充值记录",
    "lifestyle_phone_ledgers": "话费流水",
    "lifestyle_bank_cards": "银行卡片",
    "lifestyle_carriers": "运营平台",
    "lifestyle_card_bills": "卡片账单",
    "lifestyle_life_reports": "生活报告",
    "investment_forex": "外汇交易",
    "investment_fund_records": "基金记录",
    "investment_reports": "投资报告",
    "notifications": "通知记录",
    "notification_channels": "通知渠道",
    "notification_templates": "通知模板",
    "feature_reminder_settings": "提醒设置",
    "notification_send_logs": "发送日志",
    "activity_logs": "活动日志",
    "user_profile": "用户信息",
    "scheduled_backups": "定时备份",
    "backup_logs": "执行日志",
    "scheduled_job_state": "任务执行状态",
    "site_config": "品牌配置",
    "user_sessions": "用户会话",
    "login_audits": "登录审计",
}

# 模块分区配置（顺序决定导出页面的分组展示顺序）
MODULE_LABELS: dict[str, str] = {
    "health": "健康中心",
    "finance": "财务中心",
    "lifestyle": "生活管理",
    "investment": "投资管理",
    "notification": "通知中心",
    "system": "系统设置",
}


def _module_of(table: str) -> str:
    """按表名前缀判断数据表所属模块，未匹配到业务模块时归入系统设置。"""
    if table.startswith("health_"):
        return "health"
    if table.startswith("finance_"):
        return "finance"
    if table.startswith("lifestyle_"):
        return "lifestyle"
    if table.startswith("investment_"):
        return "investment"
    if table.startswith("notification") or table == "feature_reminder_settings":
        return "notification"
    return "system"


def get_table_list(db: Session) -> list[dict[str, Any]]:
    """获取数据库所有表名及行数（仅业务表，排除系统表），附中文映射与模块归属信息。

    Returns:
        每项包含 name（表名）、count（行数）、label（中文名，未映射为 None）、
        mapped（是否已配置中文映射）、module（模块键）、module_label（模块中文名）
    """
    inspector = inspect(db.bind)
    all_tables = inspector.get_table_names()
    # 排除 SQLAlchemy 内部表
    skip = {"alembic_version", "spatial_ref_sys"}
    result = []
    for table in all_tables:
        if table in skip:
            continue
        count = db.scalar(text(f"SELECT COUNT(*) FROM `{table}`"))
        module = _module_of(table)
        result.append({
            "name": table,
            "count": count or 0,
            "label": TABLE_LABELS.get(table),
            "mapped": table in TABLE_LABELS,
            "module": module,
            "module_label": MODULE_LABELS[module],
        })
    result.sort(key=lambda r: (list(MODULE_LABELS).index(r["module"]), r["name"]))
    return result


def export_tables_json(
    db: Session,
    table_names: list[str] | None = None,
    compress: bool = False,
) -> tuple[bytes, str]:
    """将指定表（或全部表）导出为 JSON 格式。

    Returns:
        (bytes 数据, 建议文件名)
    """
    inspector = inspect(db.bind)
    all_tables = set(inspector.get_table_names())
    skip = {"alembic_version", "spatial_ref_sys"}
    target = (
        [t for t in table_names if t in all_tables]
        if table_names
        else [t for t in all_tables if t not in skip]
    )
    target.sort()

    export: dict[str, list[dict[str, Any]]] = {}
    for table_name in target:
        rows = db.execute(text(f"SELECT * FROM `{table_name}`")).mappings().all()
        export[table_name] = [
            {k: _serialize_value(v) for k, v in row.items()} for row in rows
        ]

    meta = {
        "exported_at": datetime.now().isoformat(),
        "database": _parse_db_url()["database"],
        "tables": target,
        "table_count": len(target),
    }
    payload = {"meta": meta, "data": export}
    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")

    filename = _backup_filename("full" if table_names is None else "partial", ".json")
    if compress:
        buf = BytesIO()
        with ZipFile(buf, "w", ZIP_DEFLATED) as zf:
            zf.writestr(filename, raw)
        return buf.getvalue(), filename + ".zip"
    return raw, filename


def export_sql_mysqldump(
    table_names: list[str] | None = None,
) -> tuple[bytes, str]:
    """导出 SQL 备份。优先使用 mysqldump，不可用时用纯 Python 生成。

    Returns:
        (bytes 数据, 建议文件名)
    """
    try:
        return _export_sql_via_mysqldump(table_names)
    except (FileNotFoundError, RuntimeError) as exc:
        from app.core.database import SessionLocal

        db = SessionLocal()
        try:
            return _export_sql_pure_python(db, table_names)
        finally:
            db.close()


def _export_sql_via_mysqldump(
    table_names: list[str] | None = None,
) -> tuple[bytes, str]:
    """使用 mysqldump 导出 SQL 备份。"""
    params = _parse_db_url()
    mysqldump_cmd = settings.MYSQLDUMP_PATH or "mysqldump"
    cmd = [
        mysqldump_cmd,
        f"--user={params['user']}",
        f"--password={params['password']}",
        f"--host={params['host']}",
        f"--port={params['port']}",
        "--routines",
        "--triggers",
        "--single-transaction",
        "--default-character-set=utf8mb4",
        params["database"],
    ]
    if table_names:
        # 二次校验：只允许真实存在的表进入命令行，防止表名被解释成 mysqldump 参数
        from app.core.database import SessionLocal

        probe = SessionLocal()
        try:
            allowed = set(inspect(probe.get_bind()).get_table_names())
        finally:
            probe.close()
        invalid = [t for t in table_names if t not in allowed]
        if invalid:
            raise ValueError(f"非法表名: {', '.join(invalid)}")
        cmd.extend(table_names)

    try:
        result = subprocess.run(cmd, capture_output=True, timeout=120, check=False)
    except FileNotFoundError:
        raise RuntimeError("mysqldump 不可用，将使用纯 Python 方式生成 SQL")

    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"mysqldump 执行失败: {stderr}")

    sql = result.stdout
    filename = _backup_filename("sql", ".sql")
    return sql, filename


def _export_sql_pure_python(
    db: Session,
    table_names: list[str] | None = None,
) -> tuple[bytes, str]:
    """纯 Python 方式生成 SQL（不依赖 mysqldump）。"""
    from sqlalchemy import inspect, text

    inspector = inspect(db.bind)
    all_tables = set(inspector.get_table_names())
    skip = {"alembic_version", "spatial_ref_sys"}
    target = (
        [t for t in table_names if t in all_tables]
        if table_names
        else [t for t in all_tables if t not in skip]
    )
    target.sort()

    lines: list[str] = []
    lines.append(f"-- Pure Python SQL 备份")
    lines.append(f"-- 导出时间: {datetime.now().isoformat()}")
    lines.append(f"-- 数据库: {_parse_db_url()['database']}")
    lines.append("")
    lines.append("SET NAMES utf8mb4;")
    lines.append("SET FOREIGN_KEY_CHECKS = 0;")
    lines.append("")

    for table_name in target:
        # 获取建表语句
        create_stmt = db.execute(
            text(f"SHOW CREATE TABLE `{table_name}`")
        ).mappings().first()
        if not create_stmt:
            continue
        lines.append(f"-- 表: {table_name}")
        lines.append(create_stmt["Create Table"] + ";")
        lines.append("")

        # 获取数据
        rows = db.execute(text(f"SELECT * FROM `{table_name}`")).mappings().all()
        if not rows:
            continue

        columns = list(rows[0].keys())
        col_names = ", ".join(f"`{c}`" for c in columns)
        batch: list[str] = []
        for row in rows:
            vals = []
            for c in columns:
                v = row[c]
                if v is None:
                    vals.append("NULL")
                elif isinstance(v, (int, float)):
                    vals.append(str(v))
                elif isinstance(v, bool):
                    vals.append("1" if v else "0")
                elif isinstance(v, bytes):
                    vals.append(f"x'{v.hex()}'")
                else:
                    escaped = str(v).replace("'", "''").replace("\\", "\\\\")
                    vals.append(f"'{escaped}'")
            batch.append(f"({', '.join(vals)})")

        # 每500行一组 INSERT
        chunk_size = 500
        for i in range(0, len(batch), chunk_size):
            chunk = batch[i : i + chunk_size]
            lines.append(
                f"INSERT INTO `{table_name}` ({col_names}) VALUES\n"
                + ",\n".join(chunk)
                + ";"
            )
        lines.append("")

    lines.append("SET FOREIGN_KEY_CHECKS = 1;")
    lines.append("")
    lines.append("-- 备份完成")
    lines.append("")

    sql = "\n".join(lines).encode("utf-8")
    filename = _backup_filename("sql", ".sql")
    return sql, filename


def list_backup_files(
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    """分页列出备份目录中的所有备份文件。

    Args:
        page: 页码，从 1 开始
        page_size: 每页数量

    Returns:
        (当前页文件列表, 文件总数)
    """
    if not BACKUP_DIR.exists():
        return [], 0
    files = []
    for f in sorted(BACKUP_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if f.is_file():
            stat = f.stat()
            files.append({
                "filename": f.name,
                "size": stat.st_size,
                "size_display": _fmt_size(stat.st_size),
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            })
    total = len(files)
    start = (page - 1) * page_size
    return files[start : start + page_size], total


def preview_backup_file(filename: str) -> dict[str, Any]:
    """读取备份文件内容用于在线预览（超大文件自动截断）。

    Args:
        filename: 备份文件名

    Returns:
        预览结果字典，包含 filename/ext/size/size_display/content/truncated
    """
    filepath = BACKUP_DIR / filename
    if not filepath.exists() or not filepath.is_file():
        raise FileNotFoundError(f"备份文件 {filename} 不存在")
    resolved = filepath.resolve()
    if not str(resolved).startswith(str(BACKUP_DIR.resolve())):
        raise ValueError("不允许预览备份目录外的文件")
    ext = filepath.suffix.lower()
    if ext not in (".sql", ".json"):
        raise ValueError("仅支持预览 .sql / .json 格式的备份文件")

    size = filepath.stat().st_size
    truncated = size > MAX_PREVIEW_BYTES
    with open(filepath, "rb") as f:
        raw = f.read(MAX_PREVIEW_BYTES)
    content = raw.decode("utf-8", errors="replace")
    if truncated:
        content += "\n\n-- 内容过长，已截断显示（完整内容请下载后查看）\n"
    return {
        "filename": filename,
        "ext": ext,
        "size": size,
        "size_display": _fmt_size(size),
        "content": content,
        "truncated": truncated,
    }


def delete_backup_file(filename: str) -> None:
    """删除指定备份文件。"""
    filepath = BACKUP_DIR / filename
    if not filepath.exists():
        raise FileNotFoundError(f"备份文件 {filename} 不存在")
    if not filepath.is_file():
        raise ValueError(f"{filename} 不是文件")
    # 安全校验：确保路径在 BACKUP_DIR 内
    resolved = filepath.resolve()
    if not str(resolved).startswith(str(BACKUP_DIR.resolve())):
        raise ValueError("不允许删除备份目录外的文件")
    filepath.unlink()


def purge_old_backup_files(keep_days: int = 3) -> int:
    """删除备份目录中超过保留天数的备份文件，返回删除的文件数量。

    Args:
        keep_days: 保留最近多少天的备份，默认 3 天
    """
    if keep_days < 0:
        raise ValueError("保留天数不能为负数")

    cutoff = datetime.now() - timedelta(days=keep_days)
    deleted = 0
    for f in BACKUP_DIR.iterdir():
        if not f.is_file():
            continue
        if datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
            f.unlink()
            deleted += 1
    return deleted


def import_json_data(
    db: Session,
    content: bytes,
    table_names: list[str] | None = None,
) -> dict[str, Any]:
    """从 JSON 备份文件导入数据。

    Args:
        db: 数据库会话
        content: JSON 字节内容
        table_names: 可选，只导入指定表

    Returns:
        导入统计信息
    """
    payload = json.loads(content.decode("utf-8"))
    data = payload.get("data", {})
    if not data:
        raise ValueError("备份文件中没有数据")

    target_tables = set(table_names) if table_names else set(data.keys())
    stats: dict[str, int] = {}
    total = 0

    for table_name, rows in data.items():
        if table_name not in target_tables:
            continue
        if not rows:
            stats[table_name] = 0
            continue

        # 获取列信息（排除自增主键或让数据库自行处理）
        inspector = inspect(db.bind)
        columns = [c["name"] for c in inspector.get_columns(table_name)]
        # get_pk_constraint() 返回 {"constrained_columns": [...], "name": ...}，
        # 其中 constrained_columns 已经是「列名字符串列表」。
        # 原写法 {c["name"] for c in ...} 会抛 TypeError（string indices must be integers），
        # 导致整个导入 500。此处直接转成 set。
        pk_cols = set(
            inspector.get_pk_constraint(table_name).get("constrained_columns") or []
        )
        del pk_cols  # 当前插入逻辑（INSERT IGNORE 全列）用不到主键信息

        # 逐行插入（使用原生 INSERT IGNORE 避免主键冲突）
        inserted = 0
        for row in rows:
            # 过滤：只保留表中存在的列
            filtered = {k: v for k, v in row.items() if k in columns}
            if not filtered:
                continue
            col_names = ", ".join(f"`{k}`" for k in filtered)
            placeholders = ", ".join(f":{k}" for k in filtered)
            stmt = text(
                f"INSERT IGNORE INTO `{table_name}` ({col_names}) VALUES ({placeholders})"
            )
            db.execute(stmt, filtered)
            inserted += 1

        db.commit()
        stats[table_name] = inserted
        total += inserted

    return {"tables": stats, "total_inserted": total}


def write_backup_log(
    db: Session,
    user_id: int,
    name: str,
    export_format: str,
    status: str,
    *,
    schedule_id: int | None = None,
    filename: str | None = None,
    file_size: int | None = None,
    error_message: str | None = None,
) -> BackupLog:
    """写入一条备份执行日志。"""
    from datetime import datetime

    now = datetime.now()
    log = BackupLog(
        user_id=user_id,
        schedule_id=schedule_id,
        name=name,
        export_format=export_format,
        filename=filename,
        file_size=file_size,
        status=status,
        error_message=error_message,
        started_at=now,
        finished_at=now,
    )
    db.add(log)
    db.commit()
    return log


def get_backup_logs(
    db: Session,
    user_id: int,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    """分页查询备份执行日志。"""
    from sqlalchemy import desc, func, select

    total = db.scalar(
        select(func.count(BackupLog.id)).where(BackupLog.user_id == user_id)
    ) or 0
    rows = db.scalars(
        select(BackupLog)
        .where(BackupLog.user_id == user_id)
        .order_by(desc(BackupLog.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    def _log_to_dict(log: BackupLog) -> dict[str, Any]:
        return {
            "id": log.id,
            "schedule_id": log.schedule_id,
            "name": log.name,
            "export_format": log.export_format,
            "filename": log.filename,
            "file_size": log.file_size,
            "file_size_display": _fmt_size(log.file_size) if log.file_size else None,
            "status": log.status,
            "error_message": log.error_message,
            "started_at": log.started_at.isoformat(),
            "finished_at": log.finished_at.isoformat(),
            "created_at": log.created_at.isoformat(),
        }

    return [_log_to_dict(r) for r in rows], total


def clear_backup_logs(db: Session, user_id: int) -> int:
    """清除指定用户的全部备份执行日志，返回删除条数。"""
    from sqlalchemy import delete

    result = db.execute(delete(BackupLog).where(BackupLog.user_id == user_id))
    db.commit()
    return result.rowcount or 0