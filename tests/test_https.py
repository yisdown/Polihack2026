"""HTTPS launcher uses localhost by default and requires an explicit LAN flag."""

import pytest

from scripts.run_https import build_options, football_profile_settings


def test_https_launcher_localhost_and_explicit_lan(tmp_path):
    cert = tmp_path / "server.pem"
    key = tmp_path / "server-key.pem"
    cert.write_text("test certificate")
    key.write_text("test key")
    local = build_options(cert, key)
    assert local["host"] == "127.0.0.1"
    assert local["port"] == 8443
    assert local["ssl_certfile"] == str(cert)
    assert local["ssl_keyfile"] == str(key)
    assert build_options(cert, key, lan=True)["host"] == "0.0.0.0"
    with pytest.raises(ValueError):
        build_options(cert, tmp_path / "missing-key.pem")
    with pytest.raises(ValueError):
        build_options(cert, key, port=0)


def test_football_profile_uses_local_small_model_and_portrait_capture(tmp_path):
    model = tmp_path / "yolo11s.pt"
    with pytest.raises(ValueError):
        football_profile_settings(model)
    model.write_bytes(b"test")
    settings = football_profile_settings(model)
    assert settings["BLINDKICK_DETECTOR"] == "yolo"
    assert settings["BLINDKICK_MODEL_PATH"] == str(model)
    assert settings["BLINDKICK_MODEL_SIZE"] == "960"
    assert settings["BLINDKICK_CAPTURE_HEIGHT"] == "960"
    compact = football_profile_settings(model, 720)
    assert compact["BLINDKICK_CAPTURE_WIDTH"] == "720"
    assert compact["BLINDKICK_CAPTURE_HEIGHT"] == "720"
    with pytest.raises(ValueError):
        football_profile_settings(model, 640)
