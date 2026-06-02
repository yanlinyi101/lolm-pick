from backend.apns import build_payload, send_push
from backend.config import Settings


def test_build_payload_summarizes_top_recommendations():
    recs = [
        {"name_zh": "希瓦娜"}, {"name_zh": "李青"}, {"name_zh": "赵信"}, {"name_zh": "亚托克斯"},
    ]
    payload = build_payload(recs)
    assert "希瓦娜" in payload["aps"]["alert"]["body"]
    assert "李青" in payload["aps"]["alert"]["body"]
    assert "赵信" in payload["aps"]["alert"]["body"]
    assert "亚托克斯" not in payload["aps"]["alert"]["body"]


def test_build_payload_handles_empty():
    payload = build_payload([])
    assert "aps" in payload


def test_send_push_noop_when_unconfigured():
    settings = Settings(apns_key_path="", apns_key_id="", apns_team_id="", apns_bundle_id="")
    result = send_push(settings, device_token="abc", recommendations=[{"name_zh": "希瓦娜"}])
    assert result is False


def test_send_push_noop_when_no_device_token():
    settings = Settings(
        apns_key_path="/tmp/key.p8", apns_key_id="K", apns_team_id="T", apns_bundle_id="com.x.y"
    )
    result = send_push(settings, device_token=None, recommendations=[{"name_zh": "希瓦娜"}])
    assert result is False
