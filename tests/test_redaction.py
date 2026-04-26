from cogneye.redaction import REDACTION, Redactor
import unittest


class RedactionTests(unittest.TestCase):
    def test_redacts_sensitive_keys_and_strings(self):
        result = Redactor().redact(
            {
                "api_key": "sk-abcdefghijklmnopqrstuvwxyz123456",
                "message": "Contact user@example.com with card 4111 1111 1111 1111",
            }
        )

        self.assertEqual(result.value["api_key"], REDACTION)
        self.assertNotIn("user@example.com", result.value["message"])
        self.assertNotIn("4111", result.value["message"])
        self.assertGreaterEqual(
            {finding.rule_id for finding in result.findings},
            {"sensitive_key", "email", "credit_card"},
        )


if __name__ == "__main__":
    unittest.main()
