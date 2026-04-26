from __future__ import annotations

from pathlib import Path
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cogneye.sdk import CognEyeClient


def main() -> None:
    endpoint = os.getenv("COGNEYE_ENDPOINT", "http://127.0.0.1:8080")
    api_key = os.getenv("COGNEYE_API_KEY", "dev-key")
    client = CognEyeClient(endpoint=endpoint, api_key=api_key, project_id="demo")
    with client.trace(
        "refund-support-agent",
        session_id="session-demo-001",
        user_id="user-demo-123",
        tags=["demo", "support"],
        metadata={"agent.version": "0.1.0", "deployment.environment": "local"},
    ) as trace:
        with trace.span("retrieve-refund-policy", kind="retrieval", input={"query": "refund window"}) as span:
            time.sleep(0.02)
            span.set_output({"documents": [{"id": "policy-returns", "score": 0.94}]})

        with trace.span(
            "call-router-model",
            kind="llm",
            input={"messages": [{"role": "user", "content": "Can I return a camera after 20 days?"}]},
            attributes={"gen_ai.provider.name": "example", "gen_ai.request.model": "demo-model"},
        ) as span:
            time.sleep(0.03)
            span.set_usage(input_tokens=138, output_tokens=64, cost_usd=0.0021)
            span.set_output({"message": "The item is inside the 30 day return window."})

        with trace.span(
            "send-refund-email",
            kind="tool",
            input={"to": "customer@example.com", "template": "refund_instructions"},
            attributes={"tool.name": "send_email", "tool.risk": "high", "approval.granted": True},
        ) as span:
            time.sleep(0.01)
            span.set_output({"status": "queued"})

        trace.score("answer_helpfulness", value=0.92, label="pass")

    client.flush()
    client.close()
    print(f"Sent demo trace to {endpoint.rstrip('/')}/ui")


if __name__ == "__main__":
    main()
