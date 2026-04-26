from cogneye.sdk import CognEyeClient
import unittest


class DummyTransport:
    def __init__(self):
        self.sent = []

    def send(self, envelope):
        self.sent.append(envelope)


class SdkTests(unittest.TestCase):
    def test_sdk_builds_trace_envelope_and_redacts(self):
        transport = DummyTransport()
        client = CognEyeClient(project_id="sdk-test", async_mode=False, transport=transport)

        with client.trace("agent", session_id="s1") as trace:
            with trace.span("model", kind="llm", input={"email": "person@example.com"}) as span:
                span.set_usage(input_tokens=2, output_tokens=3, cost_usd=0.001)
                span.set_output({"answer": "ok"})

        self.assertEqual(len(transport.sent), 1)
        envelope = transport.sent[0]
        self.assertEqual(envelope["trace"]["name"], "agent")
        self.assertEqual(envelope["spans"][0]["usage"]["total_tokens"], 5)
        self.assertEqual(envelope["spans"][0]["attributes"]["openinference.span.kind"], "LLM")
        self.assertNotIn("person@example.com", str(envelope))


if __name__ == "__main__":
    unittest.main()
