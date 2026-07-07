import re


def test_save_push_subscription_via_settings_json_route(test_client, db_session):
    settings_page = test_client.get("/settings")
    csrf_token = re.search(r'csrfToken:\s*"([^"]+)"', settings_page.text).group(1)

    response = test_client.post(
        "/settings/subscriptions",
        headers={
            "X-CSRF-Token": csrf_token,
            "Origin": "http://testserver",
        },
        json={
            "endpoint": "https://example.com/subscription/1",
            "p256dh": "key",
            "auth": "auth",
            "enabled": True,
            "reminder_time": "21:15",
            "timezone": "Asia/Ho_Chi_Minh",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["enabled"] is True
    assert payload["reminder_time"] == "21:15"
