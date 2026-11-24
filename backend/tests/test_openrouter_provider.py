import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.ai.providers.openrouter_provider import (
    OpenRouterProvider,
    OpenRouterResponseError,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
        self.text = json.dumps(payload)

    def json(self):
        return self.payload


class OpenRouterProviderTests(unittest.TestCase):
    def setUp(self):
        self.provider = OpenRouterProvider(
            api_key="test-key",
            model="inclusionai/ling-3.0-flash",
        )

    def test_build_payload_forces_the_analysis_function(self):
        payload = self.provider._build_payload("Analiza esta llamada")

        self.assertEqual(payload["tool_choice"], {
            "type": "function",
            "function": {"name": "submit_call_analysis"},
        })
        self.assertFalse(payload["parallel_tool_calls"])
        self.assertEqual(payload["tools"][0]["function"]["name"], "submit_call_analysis")
        self.assertEqual(
            payload["tools"][0]["function"]["parameters"]["required"],
            ["analysis"],
        )

    def test_extract_content_uses_the_forced_tool_arguments(self):
        analysis = {"diagnostico_prospecto": {"llamada_evaluable": False}}
        response = FakeResponse({
            "choices": [{
                "finish_reason": "tool_calls",
                "message": {
                    "content": "El análisis está listo.",
                    "tool_calls": [{
                        "type": "function",
                        "function": {
                            "name": "submit_call_analysis",
                            "arguments": json.dumps({"analysis": analysis}),
                        },
                    }],
                },
            }],
        })

        result = self.provider._extract_content(response)

        self.assertEqual(json.loads(result), analysis)

    def test_extract_content_rejects_a_different_tool(self):
        response = FakeResponse({
            "choices": [{
                "message": {
                    "tool_calls": [{
                        "type": "function",
                        "function": {
                            "name": "otra_funcion",
                            "arguments": '{"analysis": {}}',
                        },
                    }],
                },
            }],
        })

        with self.assertRaises(OpenRouterResponseError):
            self.provider._extract_content(response)


if __name__ == "__main__":
    unittest.main()
