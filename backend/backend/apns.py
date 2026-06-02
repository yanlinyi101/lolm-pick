import time

import httpx
import jwt

from backend.config import Settings

APNS_PROD = "https://api.push.apple.com"
APNS_SANDBOX = "https://api.sandbox.push.apple.com"


def build_payload(recommendations: list[dict]) -> dict:
    """Build the APNs payload summarizing the top 3 recommended heroes."""
    top = [r.get("name_zh", "") for r in recommendations[:3]]
    body = "推荐：" + " ".join(top) + " 克制当前对手阵容" if top else "已生成选人建议"
    return {
        "aps": {
            "alert": {"title": "LOLM 选人建议", "body": body},
            "sound": "default",
        }
    }


def _make_jwt(settings: Settings) -> str:
    with open(settings.apns_key_path, "r", encoding="utf-8") as f:
        key = f.read()
    return jwt.encode(
        {"iss": settings.apns_team_id, "iat": int(time.time())},
        key,
        algorithm="ES256",
        headers={"kid": settings.apns_key_id},
    )


def send_push(settings: Settings, device_token: str | None, recommendations: list[dict]) -> bool:
    """Send an APNs push. Returns True if sent, False if skipped or failed.

    No-ops (returns False) when APNs is not configured or no device token is given,
    so the API works without an Apple Developer account.
    """
    if not settings.apns_configured or not device_token:
        return False
    base = APNS_SANDBOX if settings.apns_use_sandbox else APNS_PROD
    token = _make_jwt(settings)
    payload = build_payload(recommendations)
    try:
        with httpx.Client(http2=True, timeout=10) as client:
            resp = client.post(
                f"{base}/3/device/{device_token}",
                headers={
                    "authorization": f"bearer {token}",
                    "apns-topic": settings.apns_bundle_id,
                    "apns-push-type": "alert",
                },
                json=payload,
            )
        return resp.status_code == 200
    except Exception as exc:  # network/credential errors must not break the API
        print(f"[apns] push failed: {exc}")
        return False
