"""FlyPix SDK wrapper. SDK 5.5.x method names differ from the public docs; see docs/flypix.md."""

from flypix import Flypix, models

from cassini.config import env


def client() -> Flypix:
    """Authenticated client. Use as `with client() as c:`."""
    return Flypix(security=models.Security(api_key=env("FLYPIX_API_KEY")))


def ok(result):
    """Return an SDK result, or exit with the API's message when it is an ErrorModel."""
    if isinstance(result, models.ErrorModel):
        raise SystemExit(f"FlyPix API error {result.status}: {result.title} - {result.detail}")
    return result


def tenant_id(c: Flypix) -> str:
    """FLYPIX_TENANT_ID from .env, else the first tenant of the API key's user."""
    configured = env("FLYPIX_TENANT_ID", required=False)
    if configured:
        return configured
    tenants = ok(c.users.get_tenants_for_user())
    if not tenants:
        raise SystemExit("This FlyPix user has no tenant. Create a workspace in app.flypix.ai.")
    return tenants[0].tenant_id
