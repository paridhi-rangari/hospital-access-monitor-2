from fastapi import APIRouter, Depends

from backend.app.database import query
from backend.app.security import require_roles

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(user=Depends(require_roles("security_officer"))):
    kpis = query(
        """
        SELECT (SELECT COUNT(*) FROM access_logs)                                AS access_logs,
               (SELECT COUNT(*) FROM alerts WHERE status = 'open')               AS open_alerts,
               (SELECT COUNT(*) FROM alerts
                 WHERE status = 'open' AND risk_score >= 80)                     AS high_risk_open,
               (SELECT COUNT(*) FROM alerts WHERE status = 'confirmed')          AS confirmed_alerts,
               (SELECT COUNT(*) FROM alerts WHERE status = 'false_alarm')        AS false_alarms
        """,
        one=True,
    )
    by_day = query(
        """
        SELECT (l.accessed_at AT TIME ZONE 'UTC')::date AS day,
               COUNT(*)          AS accesses,
               COUNT(a.alert_id) AS alerts
        FROM access_logs l
        LEFT JOIN alerts a ON a.log_id = l.log_id
        WHERE l.accessed_at >= now() - interval '60 days'
        GROUP BY 1
        ORDER BY 1
        """
    )
    by_department = query(
        """
        SELECT s.department, COUNT(*) AS alerts
        FROM alerts a
        JOIN access_logs l ON l.log_id = a.log_id
        JOIN staff s       ON s.staff_id = l.staff_id
        GROUP BY s.department
        ORDER BY alerts DESC
        """
    )
    top_staff = query(
        """
        SELECT s.staff_id, s.full_name, s.role, s.department,
               COUNT(*) AS alerts, MAX(a.risk_score) AS max_risk
        FROM alerts a
        JOIN access_logs l ON l.log_id = a.log_id
        JOIN staff s       ON s.staff_id = l.staff_id
        GROUP BY s.staff_id, s.full_name, s.role, s.department
        ORDER BY alerts DESC, max_risk DESC
        LIMIT 8
        """
    )
    return {"kpis": kpis, "by_day": by_day,
            "by_department": by_department, "top_staff": top_staff}