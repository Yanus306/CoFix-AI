import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import ai_feedback_pipeline as analysis
import issue_quiz as quiz
import learning_chatbot as chatbot


class GeminiRuntimeTests(unittest.TestCase):
    def test_all_three_features_limit_ai_requests_to_twenty_seconds(self):
        captured_timeouts = []

        class FakeHttpOptions:
            def __init__(self, *, timeout):
                self.timeout = timeout

        def make_client(**kwargs):
            captured_timeouts.append(kwargs["http_options"].timeout)
            return SimpleNamespace(
                models=SimpleNamespace(
                    generate_content=lambda **_kwargs: SimpleNamespace(
                        text='{"issues": [], "improvements": []}'
                    )
                )
            )

        google_module = ModuleType("google")
        genai_module = ModuleType("google.genai")
        types_module = ModuleType("google.genai.types")
        genai_module.Client = make_client
        genai_module.types = types_module
        types_module.HttpOptions = FakeHttpOptions
        google_module.genai = genai_module

        fake_modules = {
            "google": google_module,
            "google.genai": genai_module,
            "google.genai.types": types_module,
        }
        with patch.dict(sys.modules, fake_modules), patch.dict(
            "os.environ", {"GEMINI_API_KEY": "test-key"}, clear=True
        ):
            analysis.request_ai_feedback(
                "print('hello')",
                [],
                [],
                SimpleNamespace(
                    env_file="missing.env",
                    prompt_file=analysis.DEFAULT_PROMPT_FILE,
                    model="gemini-test",
                ),
            )
            quiz.request_quiz_set(
                {
                    "selected_level": "medium",
                    "problem_count": 1,
                    "issues": [
                        {
                            "dataset": "edge_case",
                            "title": "Empty input",
                            "learning_directions": ["Validate input"],
                            "code": "values[0]",
                            "guide": "Check for an empty list first.",
                        }
                    ],
                },
                SimpleNamespace(env_file="missing.env", model="gemini-test"),
            )
            chatbot.create_gemini_client(env_file="missing.env")

        self.assertEqual(captured_timeouts, [20_000, 20_000, 20_000])


if __name__ == "__main__":
    unittest.main()
