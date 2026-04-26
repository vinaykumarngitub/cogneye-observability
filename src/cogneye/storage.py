from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from .models import json_dumps, json_loads, utc_now_iso
import math
import sqlite3


class TelemetryStore:
    def __init__(self, db_path: str | Path = ".cogneye/cogneye.db") -> None:
        self.db_path = Path(db_path)
        self.init()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @contextmanager
    def _connection(self) -> sqlite3.Connection:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with self._connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS traces (
                  trace_id TEXT PRIMARY KEY,
                  project_id TEXT NOT NULL,
                  name TEXT NOT NULL,
                  session_id TEXT,
                  user_id TEXT,
                  started_at TEXT NOT NULL,
                  ended_at TEXT,
                  status TEXT NOT NULL,
                  tags_json TEXT NOT NULL,
                  metadata_json TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS spans (
                  span_id TEXT PRIMARY KEY,
                  trace_id TEXT NOT NULL,
                  project_id TEXT NOT NULL,
                  parent_span_id TEXT,
                  name TEXT NOT NULL,
                  kind TEXT NOT NULL,
                  started_at TEXT NOT NULL,
                  ended_at TEXT,
                  duration_ms REAL,
                  status TEXT NOT NULL,
                  input_json TEXT,
                  output_json TEXT,
                  attributes_json TEXT NOT NULL,
                  usage_json TEXT NOT NULL,
                  cost_usd REAL,
                  error_json TEXT,
                  created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                  event_id TEXT PRIMARY KEY,
                  trace_id TEXT NOT NULL,
                  span_id TEXT,
                  project_id TEXT NOT NULL,
                  name TEXT NOT NULL,
                  timestamp TEXT NOT NULL,
                  severity TEXT NOT NULL,
                  attributes_json TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS eval_scores (
                  score_id TEXT PRIMARY KEY,
                  trace_id TEXT NOT NULL,
                  span_id TEXT,
                  project_id TEXT NOT NULL,
                  name TEXT NOT NULL,
                  value REAL,
                  label TEXT,
                  comment TEXT,
                  metadata_json TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS security_alerts (
                  alert_id TEXT PRIMARY KEY,
                  project_id TEXT NOT NULL,
                  trace_id TEXT,
                  span_id TEXT,
                  rule_id TEXT NOT NULL,
                  title TEXT NOT NULL,
                  severity TEXT NOT NULL,
                  evidence_json TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_traces_project_started
                  ON traces(project_id, started_at DESC);
                CREATE INDEX IF NOT EXISTS idx_spans_trace
                  ON spans(trace_id, started_at ASC);
                CREATE INDEX IF NOT EXISTS idx_spans_project_kind
                  ON spans(project_id, kind, started_at DESC);
                CREATE INDEX IF NOT EXISTS idx_events_trace
                  ON events(trace_id, timestamp ASC);
                CREATE INDEX IF NOT EXISTS idx_alerts_project_created
                  ON security_alerts(project_id, created_at DESC);
                """
            )

    def ingest_envelope(
        self, envelope: dict[str, Any], alerts: list[dict[str, Any]] | None = None
    ) -> dict[str, int]:
        now = utc_now_iso()
        trace = envelope["trace"]
        spans = envelope.get("spans", [])
        events = envelope.get("events", [])
        scores = envelope.get("eval_scores", [])
        alerts = alerts or []

        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO traces (
                  trace_id, project_id, name, session_id, user_id, started_at, ended_at,
                  status, tags_json, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace["trace_id"],
                    trace["project_id"],
                    trace["name"],
                    trace.get("session_id"),
                    trace.get("user_id"),
                    trace["started_at"],
                    trace.get("ended_at"),
                    trace["status"],
                    json_dumps(trace.get("tags", [])),
                    json_dumps(trace.get("metadata", {})),
                    now,
                ),
            )
            conn.executemany(
                """
                INSERT OR REPLACE INTO spans (
                  span_id, trace_id, project_id, parent_span_id, name, kind, started_at,
                  ended_at, duration_ms, status, input_json, output_json, attributes_json,
                  usage_json, cost_usd, error_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        span["span_id"],
                        span["trace_id"],
                        span["project_id"],
                        span.get("parent_span_id"),
                        span["name"],
                        span["kind"],
                        span["started_at"],
                        span.get("ended_at"),
                        span.get("duration_ms"),
                        span["status"],
                        json_dumps(span.get("input")),
                        json_dumps(span.get("output")),
                        json_dumps(span.get("attributes", {})),
                        json_dumps(span.get("usage", {})),
                        span.get("cost_usd"),
                        json_dumps(span.get("error")),
                        now,
                    )
                    for span in spans
                ],
            )
            conn.executemany(
                """
                INSERT OR REPLACE INTO events (
                  event_id, trace_id, span_id, project_id, name, timestamp, severity,
                  attributes_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        event["event_id"],
                        event["trace_id"],
                        event.get("span_id"),
                        event["project_id"],
                        event["name"],
                        event["timestamp"],
                        event["severity"],
                        json_dumps(event.get("attributes", {})),
                        now,
                    )
                    for event in events
                ],
            )
            conn.executemany(
                """
                INSERT OR REPLACE INTO eval_scores (
                  score_id, trace_id, span_id, project_id, name, value, label, comment,
                  metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        score["score_id"],
                        score["trace_id"],
                        score.get("span_id"),
                        score["project_id"],
                        score["name"],
                        score.get("value"),
                        score.get("label"),
                        score.get("comment"),
                        json_dumps(score.get("metadata", {})),
                        score.get("created_at") or now,
                    )
                    for score in scores
                ],
            )
            conn.executemany(
                """
                INSERT OR REPLACE INTO security_alerts (
                  alert_id, project_id, trace_id, span_id, rule_id, title, severity,
                  evidence_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        alert["alert_id"],
                        alert["project_id"],
                        alert.get("trace_id"),
                        alert.get("span_id"),
                        alert["rule_id"],
                        alert["title"],
                        alert["severity"],
                        json_dumps(alert.get("evidence", {})),
                        alert.get("created_at") or now,
                    )
                    for alert in alerts
                ],
            )
        return {
            "traces": 1,
            "spans": len(spans),
            "events": len(events),
            "eval_scores": len(scores),
            "security_alerts": len(alerts),
        }

    def list_traces(self, project_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        params: list[Any] = []
        where = ""
        if project_id:
            where = "WHERE project_id = ?"
            params.append(project_id)
        params.append(max(1, min(limit, 500)))
        with self._connection() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM traces
                {where}
                ORDER BY started_at DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
            traces = [self._trace_from_row(row) for row in rows]
            trace_ids = [trace["trace_id"] for trace in traces]
            counts = self._span_counts(conn, trace_ids)
            alert_counts = self._alert_counts(conn, trace_ids)
        for trace in traces:
            trace["span_count"] = counts.get(trace["trace_id"], 0)
            trace["alert_count"] = alert_counts.get(trace["trace_id"], 0)
        return traces

    def get_trace(self, trace_id: str) -> dict[str, Any] | None:
        with self._connection() as conn:
            trace_row = conn.execute("SELECT * FROM traces WHERE trace_id = ?", (trace_id,)).fetchone()
            if not trace_row:
                return None
            spans = [
                self._span_from_row(row)
                for row in conn.execute(
                    "SELECT * FROM spans WHERE trace_id = ? ORDER BY started_at ASC", (trace_id,)
                ).fetchall()
            ]
            events = [
                self._event_from_row(row)
                for row in conn.execute(
                    "SELECT * FROM events WHERE trace_id = ? ORDER BY timestamp ASC", (trace_id,)
                ).fetchall()
            ]
            scores = [
                self._score_from_row(row)
                for row in conn.execute(
                    "SELECT * FROM eval_scores WHERE trace_id = ? ORDER BY created_at ASC", (trace_id,)
                ).fetchall()
            ]
            alerts = [
                self._alert_from_row(row)
                for row in conn.execute(
                    "SELECT * FROM security_alerts WHERE trace_id = ? ORDER BY created_at DESC",
                    (trace_id,),
                ).fetchall()
            ]
        return {"trace": self._trace_from_row(trace_row), "spans": spans, "events": events, "eval_scores": scores, "security_alerts": alerts}

    def list_alerts(
        self, project_id: str | None = None, severity: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if severity:
            clauses.append("severity = ?")
            params.append(severity)
        where = "WHERE " + " AND ".join(clauses) if clauses else ""
        params.append(max(1, min(limit, 500)))
        with self._connection() as conn:
            rows = conn.execute(
                f"SELECT * FROM security_alerts {where} ORDER BY created_at DESC LIMIT ?", params
            ).fetchall()
        return [self._alert_from_row(row) for row in rows]

    def add_eval_score(self, score: dict[str, Any]) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO eval_scores (
                  score_id, trace_id, span_id, project_id, name, value, label, comment,
                  metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    score["score_id"],
                    score["trace_id"],
                    score.get("span_id"),
                    score.get("project_id", "default"),
                    score["name"],
                    score.get("value"),
                    score.get("label"),
                    score.get("comment"),
                    json_dumps(score.get("metadata", {})),
                    score.get("created_at") or utc_now_iso(),
                ),
            )

    def summary(self, project_id: str | None = None) -> dict[str, Any]:
        traces = self.list_traces(project_id=project_id, limit=500)
        trace_ids = [trace["trace_id"] for trace in traces]
        spans: list[dict[str, Any]] = []
        alerts: list[dict[str, Any]] = []
        with self._connection() as conn:
            for trace_id in trace_ids:
                spans.extend(
                    self._span_from_row(row)
                    for row in conn.execute("SELECT * FROM spans WHERE trace_id = ?", (trace_id,)).fetchall()
                )
            if project_id:
                alert_rows = conn.execute(
                    "SELECT * FROM security_alerts WHERE project_id = ? ORDER BY created_at DESC LIMIT 500",
                    (project_id,),
                ).fetchall()
            else:
                alert_rows = conn.execute(
                    "SELECT * FROM security_alerts ORDER BY created_at DESC LIMIT 500"
                ).fetchall()
            alerts = [self._alert_from_row(row) for row in alert_rows]

        durations = [float(span["duration_ms"]) for span in spans if span.get("duration_ms") is not None]
        cost = sum(float(span.get("cost_usd") or 0.0) for span in spans)
        token_total = 0
        for span in spans:
            usage = span.get("usage") if isinstance(span.get("usage"), dict) else {}
            token_total += int(usage.get("total_tokens") or 0)
            if not usage.get("total_tokens"):
                token_total += int(usage.get("input_tokens") or 0) + int(usage.get("output_tokens") or 0)

        status_counts = Counter(span.get("status") for span in spans)
        kind_counts = Counter(span.get("kind") for span in spans)
        severity_counts = Counter(alert.get("severity") for alert in alerts)
        error_count = status_counts.get("error", 0)
        return {
            "trace_count": len(traces),
            "span_count": len(spans),
            "error_count": error_count,
            "error_rate": error_count / len(spans) if spans else 0.0,
            "p50_latency_ms": percentile(durations, 50),
            "p95_latency_ms": percentile(durations, 95),
            "total_cost_usd": round(cost, 6),
            "total_tokens": token_total,
            "span_kinds": dict(kind_counts),
            "security_alert_count": len(alerts),
            "security_alerts_by_severity": dict(severity_counts),
            "recent_alerts": alerts[:10],
        }

    def _span_counts(self, conn: sqlite3.Connection, trace_ids: list[str]) -> dict[str, int]:
        if not trace_ids:
            return {}
        placeholders = ",".join("?" for _ in trace_ids)
        rows = conn.execute(
            f"SELECT trace_id, COUNT(*) AS count FROM spans WHERE trace_id IN ({placeholders}) GROUP BY trace_id",
            trace_ids,
        ).fetchall()
        return {row["trace_id"]: int(row["count"]) for row in rows}

    def _alert_counts(self, conn: sqlite3.Connection, trace_ids: list[str]) -> dict[str, int]:
        if not trace_ids:
            return {}
        placeholders = ",".join("?" for _ in trace_ids)
        rows = conn.execute(
            f"""
            SELECT trace_id, COUNT(*) AS count FROM security_alerts
            WHERE trace_id IN ({placeholders})
            GROUP BY trace_id
            """,
            trace_ids,
        ).fetchall()
        return {row["trace_id"]: int(row["count"]) for row in rows}

    @staticmethod
    def _trace_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "trace_id": row["trace_id"],
            "project_id": row["project_id"],
            "name": row["name"],
            "session_id": row["session_id"],
            "user_id": row["user_id"],
            "started_at": row["started_at"],
            "ended_at": row["ended_at"],
            "status": row["status"],
            "tags": json_loads(row["tags_json"], []),
            "metadata": json_loads(row["metadata_json"], {}),
            "created_at": row["created_at"],
        }

    @staticmethod
    def _span_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "span_id": row["span_id"],
            "trace_id": row["trace_id"],
            "project_id": row["project_id"],
            "parent_span_id": row["parent_span_id"],
            "name": row["name"],
            "kind": row["kind"],
            "started_at": row["started_at"],
            "ended_at": row["ended_at"],
            "duration_ms": row["duration_ms"],
            "status": row["status"],
            "input": json_loads(row["input_json"]),
            "output": json_loads(row["output_json"]),
            "attributes": json_loads(row["attributes_json"], {}),
            "usage": json_loads(row["usage_json"], {}),
            "cost_usd": row["cost_usd"],
            "error": json_loads(row["error_json"]),
            "created_at": row["created_at"],
        }

    @staticmethod
    def _event_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "event_id": row["event_id"],
            "trace_id": row["trace_id"],
            "span_id": row["span_id"],
            "project_id": row["project_id"],
            "name": row["name"],
            "timestamp": row["timestamp"],
            "severity": row["severity"],
            "attributes": json_loads(row["attributes_json"], {}),
            "created_at": row["created_at"],
        }

    @staticmethod
    def _score_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "score_id": row["score_id"],
            "trace_id": row["trace_id"],
            "span_id": row["span_id"],
            "project_id": row["project_id"],
            "name": row["name"],
            "value": row["value"],
            "label": row["label"],
            "comment": row["comment"],
            "metadata": json_loads(row["metadata_json"], {}),
            "created_at": row["created_at"],
        }

    @staticmethod
    def _alert_from_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "alert_id": row["alert_id"],
            "project_id": row["project_id"],
            "trace_id": row["trace_id"],
            "span_id": row["span_id"],
            "rule_id": row["rule_id"],
            "title": row["title"],
            "severity": row["severity"],
            "evidence": json_loads(row["evidence_json"], {}),
            "created_at": row["created_at"],
        }


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 3)
    rank = (pct / 100) * (len(ordered) - 1)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return round(ordered[int(rank)], 3)
    weight = rank - lower
    return round(ordered[lower] * (1 - weight) + ordered[upper] * weight, 3)
