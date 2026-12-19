from decimal import Decimal

from app.integrations.social.youtube_api import (
    YouTubeChannelInfo,
    YouTubeVideoStats,
    extract_youtube_channel_ref,
)
from app.services.verification_service import bio_contains_verification_code
from tests.test_applications_submissions import (
    _register_creator,
    _setup_verified_agency_and_campaign,
)


def test_bio_code_matches_anywhere_with_case_whitespace_and_invisible_chars():
    code = "SLASH-VERIFY-AB12CD34EF"
    assert bio_contains_verification_code(f"{code} welcome to my channel", code) is True
    assert bio_contains_verification_code(f"Tech reviews\n{code.lower()}\nBusiness inquiries", code) is True
    assert bio_contains_verification_code("Links below | slash - verify - ab12\u200bcd34ef | end", code) is True
    assert bio_contains_verification_code("No code present here at all", code) is False

    assert extract_youtube_channel_ref("https://www.youtube.com/@myhandle") == "@myhandle"
    assert (
        extract_youtube_channel_ref("https://www.youtube.com/channel/UC1234567890ABCDEF")
        == "UC1234567890ABCDEF"
    )
    assert extract_youtube_channel_ref("UC9876543210") == "UC9876543210"


def test_bio_code_verification_and_edit_bio_after_verified(client, monkeypatch):
    c1 = _register_creator(client, "bio_creator@example.com")

    # 1. Adding YouTube account generates unique SLASH-VERIFY-... code
    add = client.post(
        "/api/v1/creator/social-accounts",
        headers=c1,
        json={
            "platform": "youtube",
            "platform_account_id": "UC1234567890ABCDEF",
            "handle": "@mychannel",
        },
    )
    assert add.status_code == 201
    acc = add.json()
    acc_id = acc["id"]
    code = acc["bio_verification_code"]
    assert code.startswith("SLASH-VERIFY-")
    assert acc["bio_verification_status"] == "pending_bio"
    assert acc["can_edit_bio_freely"] is False

    # 2. Without API key, verification honestly reports unconfigured
    unconf = client.post(f"/api/v1/creator/social-accounts/{acc_id}/verify-bio", headers=c1)
    assert unconf.status_code == 200
    assert unconf.json()["status"] == "unconfigured"
    assert unconf.json()["bio_verification_status"] == "pending_bio"

    # 2b. Wrong submitted code rejected before API check
    mismatch = client.post(
        f"/api/v1/creator/social-accounts/{acc_id}/verify-bio",
        headers=c1,
        json={"code": "SLASH-VERIFY-WRONGCODE"},
    )
    assert mismatch.status_code == 200
    assert mismatch.json()["status"] == "code_mismatch"

    # 3. Mock YouTube Data API returning lowercase code buried in middle of multiline bio -> verified!
    monkeypatch.setattr(
        "app.services.verification_service.fetch_youtube_channel_bio",
        lambda _ref: YouTubeChannelInfo(
            ok=True,
            status="ok",
            channel_id="UC1234567890ABCDEF",
            description=f"Tech videos!\nContact me | {code.lower()} | Thanks!",
        ),
    )
    ver = client.post(
        f"/api/v1/creator/social-accounts/{acc_id}/verify-bio",
        headers=c1,
        json={"code": code.lower()},
    )
    assert ver.status_code == 200
    assert ver.json()["bio_verification_status"] == "verified"

    # 4. Creator edits bio later (code removed) -> account stays verified permanently!
    monkeypatch.setattr(
        "app.services.verification_service.fetch_youtube_channel_bio",
        lambda _ref: YouTubeChannelInfo(
            ok=True,
            status="ok",
            channel_id="UC1234567890ABCDEF",
            description="Updated normal bio without the code",
        ),
    )
    recheck = client.post(f"/api/v1/creator/social-accounts/{acc_id}/verify-bio", headers=c1)
    assert recheck.json()["bio_verification_status"] == "verified"


def test_submission_owner_check_and_stats_saved_to_db(client, monkeypatch):
    a1_h, camp_id = _setup_verified_agency_and_campaign(client, monkeypatch, max_slots=2)
    c1 = _register_creator(client, "owner_check@example.com")

    # Add & verify creator's YouTube channel via mocked API
    add = client.post(
        "/api/v1/creator/social-accounts",
        headers=c1,
        json={"platform": "youtube", "platform_account_id": "UC_REAL_OWNER_123"},
    )
    code = add.json()["bio_verification_code"]
    monkeypatch.setattr(
        "app.services.verification_service.fetch_youtube_channel_bio",
        lambda _ref: YouTubeChannelInfo(
            ok=True, status="ok", channel_id="UC_REAL_OWNER_123", description=code
        ),
    )
    client.post(f"/api/v1/creator/social-accounts/{add.json()['id']}/verify-bio", headers=c1)

    # Apply and accept
    app_res = client.post(
        f"/api/v1/campaigns/{camp_id}/applications",
        headers=c1,
        json={"message": "Applying with verified YouTube channel."},
    )
    client.post(
        f"/api/v1/agency/applications/{app_res.json()['id']}/decision",
        headers=a1_h,
        json={"decision": "accepted"},
    )
    member_id = client.get("/api/v1/creator/active-campaigns", headers=c1).json()[0]["id"]

    # Mock YouTube video owned by UC_REAL_OWNER_123 with views=1200, likes=85, comments=None
    monkeypatch.setattr(
        "app.services.verification_service.fetch_youtube_video_details_and_stats",
        lambda _vid: YouTubeVideoStats(
            ok=True,
            status="ok",
            channel_id="UC_REAL_OWNER_123",
            views=Decimal(1200),
            likes=Decimal(85),
            comments=None,
        ),
    )
    sub = client.post(
        "/api/v1/creator/submissions",
        headers=c1,
        json={
            "campaign_member_id": member_id,
            "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        },
    )
    assert sub.status_code == 201
    assert sub.json()["ownership_status"] == "verified_owner"
    sub_id = sub.json()["id"]

    # Verify metrics persisted with comments staying NULL (not 0!)
    met = client.get(f"/api/v1/metrics/submissions/{sub_id}", headers=c1).json()
    by_name = {m["metric_name"]: m["metric_value"] for m in met["latest_metrics"]}
    assert by_name["views"] == 1200.0
    assert by_name["likes"] == 85.0
    assert by_name["comments"] is None

    # Mock mismatching video owner on manual sync
    monkeypatch.setattr(
        "app.services.verification_service.fetch_youtube_video_details_and_stats",
        lambda _vid: YouTubeVideoStats(
            ok=True,
            status="ok",
            channel_id="UC_SOMEONE_ELSE_999",
            views=Decimal(500),
            likes=Decimal(10),
            comments=Decimal(2),
        ),
    )
    mismatch = client.post(f"/api/v1/submissions/{sub_id}/sync-stats", headers=a1_h)
    assert mismatch.status_code == 200
    assert mismatch.json()["ownership_status"] == "owner_mismatch"
