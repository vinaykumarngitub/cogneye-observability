from cogneye.models import normalize_envelope
from cogneye.risk import RiskEngine
from cogneye.storage import TelemetryStore
from pathlib import Path
import unittest
from uuid import uuid4


class StorageTests(unittest.TestCase):
    def test_store_roundtrip_and_summary(self):
        test_dir = Path(".cogneye_test")
        test_dir.mkdir(exist_ok=True)
        db_path = test_dir / f"{uuid4().hex}.db"
        try:
            store = TelemetryStore(db_path)
            envelope = normalize_envelope(
                {
                    "project_id": "demo",
                    "trace": {
                        "trace_id": "trace-1",
                        "name": "agent",
                        "started_at": "2026-01-01T00:00:00+00:00",
                    },
                    "spans": [
                        {
                            "span_id": "span-1",
                            "trace_id": "trace-1",
                            "name": "call-model",
                            "kind": "llm",
                            "started_at": "2026-01-01T00:00:00+00:00",
                            "ended_at": "2026-01-01T00:00:01+00:00",
                            "usage": {"input_tokens": 10, "output_tokens": 5},
                            "cost_usd": 0.01,
                        }
                    ],
                }
            )
            alerts = RiskEngine().assess_envelope(envelope)
            counts = store.ingest_envelope(envelope, alerts)

            self.assertEqual(counts["traces"], 1)
            trace = store.get_trace("trace-1")
            self.assertIsNotNone(trace)
            self.assertEqual(trace["spans"][0]["duration_ms"], 1000)

            summary = store.summary(project_id="demo")
            self.assertEqual(summary["trace_count"], 1)
            self.assertEqual(summary["span_count"], 1)
            self.assertEqual(summary["total_tokens"], 15)
            self.assertEqual(summary["total_cost_usd"], 0.01)
        finally:
            for path in test_dir.glob(f"{db_path.name}*"):
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
