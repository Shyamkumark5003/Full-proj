"""Test settings: the tests must never call a real n8n."""
import os

os.environ["N8N_BASE_URL"] = ""
