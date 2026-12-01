"""
Smoke test runner for AI Campus Placement Agent.
Executes pytest unit test suite, and checks Gemini API connectivity if an API key is configured.
"""

import subprocess
import sys


def run_tests():
    print("Running automated unit test suite via pytest...")
    res = subprocess.run([sys.executable, "-m", "pytest", "tests", "-v"], check=False)
    if res.returncode != 0:
        print("Test suite execution failed.")
        return res.returncode

    print("All unit tests passed successfully!")

    from utils.gemini import generate_text_response, is_ai_configured

    if not is_ai_configured():
        print("Notice: Active LLM provider is not configured. Skipping live API check.")
        return 0

    try:
        response = generate_text_response("Reply with a brief greeting.", "Say hello", max_retries=0)
        print("LLM provider connection test succeeded:", response.text)
    except Exception as e:
        print(f"Warning: LLM provider live check could not connect: {e}")

    return 0


if __name__ == "__main__":
    sys.exit(run_tests())
