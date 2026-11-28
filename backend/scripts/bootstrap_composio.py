import sys

from composio import Composio
from composio.exceptions import ComposioError
from composio_client import APIError

from core.config import ComposioSettings

GMAIL_TOOLKIT = "gmail"
AUTH_CONFIG_ENV_KEY = "BELO_COMPOSIO__GMAIL_AUTH_CONFIG_ID"
MANAGED_AUTH_TYPE = "use_composio_managed_auth"
LISTENER_INSTRUCTIONS = """
Dev listener (export the same secret in this shell and in the root .env):
  export COMPOSIO_WEBHOOK_SECRET=$(openssl rand -hex 32)
  composio dev triggers listen --forward http://localhost:8000/webhooks/mail
"""


def main() -> int:
    settings = ComposioSettings()
    if settings.api_key is None:
        print("BELO_COMPOSIO__API_KEY is not set", file=sys.stderr)
        return 1
    try:
        composio = Composio(api_key=settings.api_key.get_secret_value())
        auth_config_id = _managed_auth_config_id(composio)
    except (ComposioError, APIError) as error:
        print(f"Composio error: {error}", file=sys.stderr)
        return 1
    print(f"{AUTH_CONFIG_ENV_KEY}={auth_config_id}")
    print(LISTENER_INSTRUCTIONS)
    return 0


def _managed_auth_config_id(composio: Composio) -> str:
    existing_configs = composio.auth_configs.list(
        toolkit_slug=GMAIL_TOOLKIT, is_composio_managed=True
    )
    if existing_configs.items:
        return existing_configs.items[0].id
    created_config = composio.auth_configs.create(
        toolkit=GMAIL_TOOLKIT, options={"type": MANAGED_AUTH_TYPE, "name": "Belo gmail"}
    )
    return created_config.id


if __name__ == "__main__":
    sys.exit(main())
