"""Evaluate alert coverage against confirmed risk events."""
import argparse
import json
import os
from datetime import timedelta

import psycopg

LEVELS = {"green": 0, "yellow": 1, "orange": 2, "red": 3}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tolerance-hours", type=float, default=6)
    args = parser.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        events = connection.execute("SELECT id, zone_id, occurred_at, severity FROM risk_events WHERE confirmed = TRUE").fetchall()
        alerts = connection.execute("SELECT id, zone_id, level, score, created_at, valid_from, valid_until FROM alerts").fetchall()
        matched_events = 0
        matched_alerts: set[str] = set()
        for event_id, zone_id, occurred_at, severity in events:
            candidates = [alert for alert in alerts if alert[1] == zone_id and alert[4] <= occurred_at
                          and alert[5] <= occurred_at + timedelta(hours=args.tolerance_hours)
                          and alert[6] >= occurred_at - timedelta(hours=args.tolerance_hours)
                          and LEVELS.get(alert[2], 0) >= LEVELS.get(severity, 0)]
            if candidates:
                best = max(candidates, key=lambda alert: alert[3])
                lead_hours = (occurred_at - best[4]).total_seconds() / 3600
                connection.execute("""
                  INSERT INTO alert_evaluations (alert_id, event_id, matched, lead_hours, notes)
                  VALUES (%s, %s, TRUE, %s, 'matched by zone, time window and level')
                  ON CONFLICT (alert_id, event_id) DO UPDATE SET matched = TRUE, lead_hours = EXCLUDED.lead_hours
                """, (best[0], event_id, lead_hours))
                matched_events += 1
                matched_alerts.add(str(best[0]))
        connection.commit()
        event_recall = matched_events / len(events) if events else None
        alert_precision = len(matched_alerts) / len(alerts) if alerts else None
        print(json.dumps({"confirmed_events": len(events), "alerts": len(alerts), "matched_events": matched_events,
                          "event_recall": event_recall, "alert_precision": alert_precision}, indent=2))


if __name__ == "__main__":
    main()
