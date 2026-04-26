from cogneye.otel import parse_otlp_json
import unittest


class OtelTests(unittest.TestCase):
    def test_parse_otlp_json_trace_payload(self):
        payload = {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [
                            {"key": "service.name", "value": {"stringValue": "agent-service"}},
                            {"key": "cogneye.project_id", "value": {"stringValue": "otel-demo"}},
                        ]
                    },
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "traceId": "abc123",
                                    "spanId": "def456",
                                    "name": "chat",
                                    "startTimeUnixNano": "1770000000000000000",
                                    "endTimeUnixNano": "1770000001000000000",
                                    "attributes": [
                                        {"key": "openinference.span.kind", "value": {"stringValue": "LLM"}},
                                        {"key": "llm.token_count.total", "value": {"intValue": "42"}},
                                    ],
                                }
                            ]
                        }
                    ],
                }
            ]
        }

        envelopes = parse_otlp_json(payload)
        self.assertEqual(len(envelopes), 1)
        self.assertEqual(envelopes[0]["project_id"], "otel-demo")
        self.assertEqual(envelopes[0]["spans"][0]["kind"], "llm")
        self.assertEqual(envelopes[0]["spans"][0]["usage"]["total_tokens"], 42)


if __name__ == "__main__":
    unittest.main()
