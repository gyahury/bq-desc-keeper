from bq_desc_keeper.auth import credentials_source


def test_source_from_environment_variable(monkeypatch):
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/keys/sa.json")
    assert credentials_source() == "/keys/sa.json (GOOGLE_APPLICATION_CREDENTIALS)"


def test_source_from_gcloud_config_dir(monkeypatch, tmp_path):
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.setenv("CLOUDSDK_CONFIG", str(tmp_path))
    adc = tmp_path / "application_default_credentials.json"
    adc.write_text("{}", encoding="utf-8")
    assert credentials_source() == str(adc)


def test_source_without_local_credentials(monkeypatch, tmp_path):
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.setenv("CLOUDSDK_CONFIG", str(tmp_path))
    assert credentials_source().startswith("runtime environment")
