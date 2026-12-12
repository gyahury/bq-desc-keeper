import pytest


@pytest.fixture(autouse=True)
def no_real_credentials(monkeypatch):
    """Keep tests off the network: never look up real Google credentials."""
    from bq_desc_keeper import auth

    def fake():
        return {
            "account": "tester@example.com",
            "kind": "user",
            "source": "/fake/application_default_credentials.json",
            "project": "my_project",
        }

    monkeypatch.setattr(auth, "describe_credentials", fake)
