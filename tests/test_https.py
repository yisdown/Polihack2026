"""HTTPS launcher uses localhost by default and requires an explicit LAN flag."""

import pytest

from scripts.run_https import build_options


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
