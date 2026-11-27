"""FlyPix SDK wrapper. SDK 5.5.x method names differ from the public docs; see docs/flypix.md."""

from flypix import Flypix, models

from cassini.config import env


def client() -> Flypix:
    """Authenticated client. Use as `with client() as c:`."""
    return Flypix(security=models.Security(api_key=env("FLYPIX_API_KEY")))


def tenant_id(c: Flypix) -> str:
    """FLYPIX_TENANT_ID from .env, else the first tenant of the API key's user."""
    configured = env("FLYPIX_TENANT_ID", required=False)
    if configured:
        return configured
    tenants = c.users.get_tenants_for_user()
    first = tenants[0] if isinstance(tenants, list) else tenants
    return first.tenant_id
