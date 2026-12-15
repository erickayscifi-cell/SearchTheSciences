"""API keys for the paper-search services, read from the environment or a local .env file.

    from sciences.config import get, require
    token = require("ADS_API_TOKEN")
    email = get("CONTACT_EMAIL")

Real environment variables win over .env. See .env.example for the list of variables.
"""
import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

KEYS = {
    "ADS_API_TOKEN": "https://ui.adsabs.harvard.edu/user/settings/token",
    "OPENALEX_API_KEY": "https://openalex.org/settings/api",
    "NCBI_API_KEY": "https://www.ncbi.nlm.nih.gov/account/ (Account settings > API Key Management)",
    "SEMANTIC_SCHOLAR_API_KEY": "https://www.semanticscholar.org/product/api#api-key-form",
    "CORE_API_KEY": "https://core.ac.uk/services/api",
    "CONTACT_EMAIL": "your own email address",
}


def load_env(path=ENV_FILE):
    """Copy KEY=value lines from .env into os.environ, without overriding existing variables."""
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip("'\"")
        if value:
            os.environ.setdefault(key, value)


def get(name, default=None):
    """Return the value of `name`, or `default` if unset or empty."""
    return os.environ.get(name) or default


def require(name):
    """Return the value of `name`, or exit with a hint on where to get it."""
    value = get(name)
    if not value:
        where = KEYS.get(name, "see .env.example")
        raise SystemExit(f"{name} is not set. Get it from {where} and add it to .env")
    return value


def status():
    """Print which keys are set (values are never printed)."""
    for name in KEYS:
        print(f"{name:26s} {'set' if get(name) else '-'}")


load_env()

if __name__ == "__main__":
    status()
