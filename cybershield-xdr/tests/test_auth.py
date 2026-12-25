"""Tests for cybershield/auth.py."""
import time
from pathlib import Path
from cybershield.auth import AuthManager


def test_sign_verify_roundtrip():
    tok = "deadbeef" * 8
    sig = AuthManager.sign("hello world", tok)
    assert AuthManager.verify("hello world", sig, tok) is True


def test_verify_rejects_wrong_token():
    sig = AuthManager.sign("payload", "token-a")
    assert AuthManager.verify("payload", sig, "token-b") is False


def test_verify_rejects_tampered_payload():
    tok = "aabbccdd" * 8
    sig = AuthManager.sign("original", tok)
    assert AuthManager.verify("tampered", sig, tok) is False


def test_generate_saves_to_file(tmp_path):
    p = tmp_path / ".token"
    tok = AuthManager.generate_and_save(p)
    assert p.exists()
    assert len(tok) == 64                    # 32 bytes → 64 hex chars
    assert p.read_text().strip() == tok


def test_load_reads_file(tmp_path):
    p = tmp_path / ".token"
    p.write_text("  my_secret_token  \n", encoding="ascii")
    assert AuthManager.load(p) == "my_secret_token"


def test_one_time_link_contains_expected_params(tmp_path):
    tok = AuthManager.generate_and_save(tmp_path / ".token")
    url, nonce = AuthManager.make_one_time_link("http://127.0.0.1:5000", tok)
    assert f"nonce={nonce}" in url
    assert "ts=" in url
    assert "sig=" in url


def test_one_time_link_sig_is_verifiable(tmp_path):
    tok = AuthManager.generate_and_save(tmp_path / ".token")
    url, nonce = AuthManager.make_one_time_link("http://127.0.0.1:5000", tok)
    # Parse ts and sig from the URL
    from urllib.parse import urlparse, parse_qs
    qs = parse_qs(urlparse(url).query)
    ts_val = qs["ts"][0]
    sig_val = qs["sig"][0]
    # Verify the signature independently
    assert AuthManager.verify(f"{nonce}:{ts_val}", sig_val, tok) is True


def test_one_time_link_different_nonces_each_call(tmp_path):
    tok = AuthManager.generate_and_save(tmp_path / ".token")
    _, n1 = AuthManager.make_one_time_link("http://127.0.0.1:5000", tok)
    _, n2 = AuthManager.make_one_time_link("http://127.0.0.1:5000", tok)
    assert n1 != n2
