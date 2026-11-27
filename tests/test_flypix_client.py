import pytest
from flypix import models

from cassini.flypix_client import ok, tenant_id


class FakeUsers:
    def __init__(self, result):
        self.result = result

    def get_tenants_for_user(self):
        return self.result


class FakeClient:
    def __init__(self, result):
        self.users = FakeUsers(result)


def test_first_tenant_is_used(monkeypatch):
    monkeypatch.delenv("FLYPIX_TENANT_ID", raising=False)
    tenants = [models.TenantResponse(name="team", tenant_id="t-1")]
    assert tenant_id(FakeClient(tenants)) == "t-1"


def test_configured_tenant_wins(monkeypatch):
    monkeypatch.setenv("FLYPIX_TENANT_ID", "t-env")
    assert tenant_id(FakeClient([])) == "t-env"


def test_error_model_exits_with_message():
    err = models.ErrorModel(status=403, title="Forbidden", detail="no access")
    with pytest.raises(SystemExit, match="403"):
        ok(err)
