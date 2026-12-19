from cryptography.fernet import Fernet

from app.core.config import get_settings
from app.routers.v1.oauth_google import build_google_login_url, build_youtube_connect_url


def test_google_oauth_unconfigured_by_default(client):
    st = client.get("/api/v1/auth/google/status")
    assert st.status_code == 200
    assert st.json()["enabled"] is False
    assert st.json()["status"] == "unconfigured"

    assert client.get("/api/v1/auth/google/login", follow_redirects=False).status_code == 503


def test_google_oauth_url_generation_and_csrf_state_rejection(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_OAUTH_ENABLED", "true")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "test-google-client-secret")
    monkeypatch.setenv("GOOGLE_OAUTH_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/google/callback")
    monkeypatch.setenv("YOUTUBE_INTEGRATION_ENABLED", "true")
    monkeypatch.setenv("YOUTUBE_OAUTH_CLIENT_ID", "test-yt-id")
    monkeypatch.setenv("YOUTUBE_OAUTH_CLIENT_SECRET", "test-yt-secret")
    monkeypatch.setenv("YOUTUBE_OAUTH_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/integrations/youtube/callback")
    monkeypatch.setenv("CREDENTIAL_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    get_settings.cache_clear()

    login_url = build_google_login_url("csrf-state-abc")
    assert "accounts.google.com/o/oauth2/v2/auth" in login_url
    assert "state=csrf-state-abc" in login_url
    assert "openid+email+profile" in login_url

    yt_url = build_youtube_connect_url("creator-1:nonce")
    assert "youtube.readonly" in yt_url
    assert "yt-analytics.readonly" in yt_url
    assert "access_type=offline" in yt_url

    # Mismatched CSRF state cookie MUST be rejected
    bad_cb = client.get(
        "/api/v1/auth/google/callback?code=fake&state=wrong-state",
        follow_redirects=False,
    )
    assert bad_cb.status_code == 400

    # Unauthenticated YouTube connect MUST be rejected
    assert (
        client.get("/api/v1/integrations/youtube/connect", follow_redirects=False).status_code
        == 401
    )
