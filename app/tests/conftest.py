"""Settings for the tests. They run before app/ is imported, because app/api/auth.py reads the key at import."""
import os

KEY = "test-key"                                   # never the real key from .env
os.environ["LOCALMIND_API_KEY"] = KEY
os.environ.pop("LLM_GATEWAY_URL", None)            # no test may reach a real model
