"""Tests for OCSClient: OCS envelope parsing, error mapping, retries."""

from __future__ import annotations

import httpx
import pytest

from nextcloud_talk_core.errors import (
    NextcloudAuthError,
    NextcloudNotFoundError,
    NextcloudOCSError,
    NextcloudTransportError,
)

from .conftest import ocs_response

# --- success / parsing ----------------------------------------------------


def test_get_unwraps_ocs_data(make_client):
    client, rec = make_client(ocs_response(200, data=[{"token": "t1"}]))
    assert client.get("/api/v4/room") == [{"token": "t1"}]
    assert rec.last.method == "GET"
    assert str(rec.last.url).endswith("/ocs/v2.php/apps/spreed/api/v4/room")


def test_statuscode_100_is_success(make_client):
    client, _ = make_client(ocs_response(100, data={"ok": True}))
    assert client.get("/api/v4/room") == {"ok": True}


def test_statuscode_201_created_is_success(make_client):
    # create_conversation / add_reaction / set_reminder return OCS 201.
    client, _ = make_client(ocs_response(201, data={"token": "t1"}))
    assert client.post("/api/v4/room", data={"roomType": 2}) == {"token": "t1"}


def test_request_sets_ocs_header(make_client):
    client, rec = make_client(ocs_response(200, data=[]))
    client.get("/api/v4/room")
    assert rec.last.headers["OCS-APIRequest"] == "true"


def test_post_sends_body(make_client):
    client, rec = make_client(ocs_response(200, data={"id": 7}))
    client.post("/api/v1/chat/abc", data={"message": "hi"})
    assert rec.last.method == "POST"
    assert b"message=hi" in rec.last.content


def test_put_sends_body(make_client):
    client, rec = make_client(ocs_response(200, data={"id": 7, "message": "edited"}))
    assert client.put("/api/v1/chat/abc/7", data={"message": "edited"}) == {"id": 7, "message": "edited"}
    assert rec.last.method == "PUT"
    assert b"message=edited" in rec.last.content


def test_delete_sends_body(make_client):
    client, rec = make_client(ocs_response(200, data={}))
    client.delete("/api/v4/room/abc/attendees", data={"attendeeId": 11})
    assert rec.last.method == "DELETE"
    assert b"attendeeId=11" in rec.last.content


def test_get_timeout_override_passed_through(make_client):
    captured = {}

    def handler(request):
        captured["ext"] = request.extensions.get("timeout")
        return ocs_response(200, data=[])

    client, _ = make_client(handler)
    client.get("/api/v1/chat/abc", params={"x": 1}, timeout=90)
    # httpx records the per-request timeout in the request extensions.
    assert captured["ext"] is not None
    assert captured["ext"].get("read") == 90


def test_app_override_targets_other_ocs_app(make_client):
    client, rec = make_client(ocs_response(200, data={"id": 1}))
    client.post("/api/v1/shares", data={"shareType": 10}, app="files_sharing")
    url = str(rec.last.url)
    assert "/ocs/v2.php/apps/files_sharing/api/v1/shares" in url
    assert "spreed" not in url


def test_default_app_is_spreed(make_client):
    client, rec = make_client(ocs_response(200, data=[]))
    client.get("/api/v4/room")
    assert "/ocs/v2.php/apps/spreed/api/v4/room" in str(rec.last.url)


# --- OCS error codes on HTTP 200 -----------------------------------------


def test_ocs_401_maps_to_auth_error(make_client):
    client, _ = make_client(ocs_response(401, message="no auth"))
    with pytest.raises(NextcloudAuthError, match="no auth"):
        client.get("/api/v4/room")


def test_ocs_404_maps_to_not_found(make_client):
    client, _ = make_client(ocs_response(404, message="gone"))
    with pytest.raises(NextcloudNotFoundError, match="gone"):
        client.get("/api/v1/chat/x")


def test_ocs_403_maps_to_generic_ocs_error(make_client):
    client, _ = make_client(ocs_response(403, message="forbidden"))
    with pytest.raises(NextcloudOCSError) as exc:
        client.get("/api/v1/chat/x/mentions")
    assert exc.value.statuscode == 403
    assert exc.value.message == "forbidden"


# --- raw HTTP error statuses ---------------------------------------------


def test_http_401_maps_to_auth_error(make_client):
    client, _ = make_client(httpx.Response(401, text="unauthorized"))
    with pytest.raises(NextcloudAuthError):
        client.get("/api/v4/room")


def test_get_with_headers_returns_data_and_headers(make_client):
    resp = ocs_response(200, data=[1])
    resp.headers["X-Chat-Last-Given"] = "42"
    client, _ = make_client(resp)
    data, headers = client.get_with_headers("/api/v1/chat/x")
    assert data == [1] and headers["x-chat-last-given"] == "42"


def test_http_304_not_modified_is_empty(make_client):
    client, _ = make_client(httpx.Response(304))
    assert client.get("/api/v1/chat/x") is None


def test_http_404_maps_to_not_found(make_client):
    client, _ = make_client(httpx.Response(404, text="nope"))
    with pytest.raises(NextcloudNotFoundError):
        client.get("/api/v4/room")


@pytest.mark.parametrize("http_status", [404, 200])
def test_not_found_carries_reason(make_client, http_status):
    client, _ = make_client(ocs_response(404, data={"error": "reminder"}, http_status=http_status))
    with pytest.raises(NextcloudNotFoundError) as exc:
        client.get("/api/v1/chat/x/1/reminder")
    assert exc.value.reason == "reminder"


@pytest.mark.parametrize("response", [httpx.Response(404, text="nope"), httpx.Response(404, json=["x"])])
def test_not_found_without_reason(make_client, response):
    client, _ = make_client(response)
    with pytest.raises(NextcloudNotFoundError) as exc:
        client.get("/api/v4/room")
    assert exc.value.reason is None


def test_http_400_maps_to_ocs_error(make_client):
    client, _ = make_client(httpx.Response(400, text="bad request"))
    with pytest.raises(NextcloudOCSError) as exc:
        client.get("/api/v4/room")
    assert exc.value.statuscode == 400


def test_non_json_body_raises_ocs_error(make_client):
    client, _ = make_client(httpx.Response(200, text="<html>not json</html>"))
    with pytest.raises(NextcloudOCSError, match="non-JSON"):
        client.get("/api/v4/room")


def test_unexpected_envelope_raises_ocs_error(make_client):
    client, _ = make_client(httpx.Response(200, json={"unexpected": True}))
    with pytest.raises(NextcloudOCSError, match="unexpected OCS envelope"):
        client.get("/api/v4/room")


# --- retries --------------------------------------------------------------


def test_get_retries_transient_5xx_then_succeeds(make_client):
    responses = [
        httpx.Response(503, text="busy"),
        httpx.Response(502, text="busy"),
        ocs_response(200, data=["ok"]),
    ]
    client, rec = make_client(responses, max_retries=2)
    assert client.get("/api/v4/room") == ["ok"]
    assert len(rec.requests) == 3  # two retries + success


def test_get_gives_up_after_max_retries(make_client):
    responses = [httpx.Response(503) for _ in range(3)]
    client, rec = make_client(responses, max_retries=2)
    with pytest.raises(NextcloudOCSError) as exc:
        client.get("/api/v4/room")
    assert exc.value.statuscode == 503
    assert len(rec.requests) == 3  # 1 initial + 2 retries


def test_transport_error_retried_then_raised(make_client):
    def boom(_request):
        raise httpx.ConnectError("connection refused")

    client, rec = make_client(boom, max_retries=2)
    with pytest.raises(NextcloudTransportError, match="transport error"):
        client.get("/api/v4/room")
    assert len(rec.requests) == 3


def test_post_is_not_retried_on_5xx(make_client):
    responses = [httpx.Response(503), ocs_response(200, data={"id": 1})]
    client, rec = make_client(responses, max_retries=2)
    with pytest.raises(NextcloudOCSError):
        client.post("/api/v1/chat/abc", data={"message": "hi"})
    assert len(rec.requests) == 1  # POST not retried


def test_4xx_not_retried(make_client):
    responses = [httpx.Response(404), ocs_response(200, data=[])]
    client, rec = make_client(responses, max_retries=2)
    with pytest.raises(NextcloudNotFoundError):
        client.get("/api/v4/room")
    assert len(rec.requests) == 1


# --- context manager ------------------------------------------------------


def test_context_manager_closes(make_client):
    client, _ = make_client(ocs_response(200, data=[]))
    with client as c:
        assert c.get("/api/v4/room") == []
    assert client._client.is_closed
