"""健康步数统计口径：同一天多时段是累计序列，当日步数取最晚时段的累计值。"""

import datetime as dt

from app.api.routes.health.steps import _steps_stats
from app.models.health import HealthSteps


def test_steps_stats_uses_latest_period(db_session):
    """先录 17 点 3000，再补录 16 点 2000，当日步数应仍为最晚时段的 3000。"""
    day = dt.date(2030, 1, 1)
    db_session.add_all(
        [
            HealthSteps(user_id=1, record_date=day, period="17-18", steps=3000),
            HealthSteps(user_id=1, record_date=day, period="16-17", steps=2000),
        ]
    )
    db_session.commit()

    stats = _steps_stats(db_session, 0, 1)

    by_day = {point["record_date"]: point["steps"] for point in stats["trend"]}
    assert by_day[day] == 3000
