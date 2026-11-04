from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


class InfraiError(Exception):
    def __init__(self, code: str, detail: dict[str, Any], status: int):
        super().__init__(detail.get("message", code))
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class Workload:
    asset_kind: str
    capability: str
    moderation_required: bool


@dataclass(frozen=True)
class RoutingDecision:
    capability: str
    exclude: str | None
    reason: str


def choose_routing(workload: Workload) -> RoutingDecision:
    if workload.asset_kind not in {"player_asset", "live_event", "moderation_queue"}:
        raise ValueError("asset_kind must identify a game backend workload")
    if workload.moderation_required:
        return RoutingDecision(workload.capability, "incumbent", "moderation queue policy")
    return RoutingDecision(workload.capability, None, "retain the incumbent for unmoderated work")


class InfraiClient:
    def __init__(self, key: str, opener: Callable[..., Any] | None = None):
        self.key = key
        self.opener = opener or urllib.request.urlopen
        self.base_url = "https://api.infrai.cc"

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                response = self.opener(request)
                status = getattr(response, "status", 200)
                envelope = json.loads(response.read().decode("utf-8"))
                if not envelope.get("ok"):
                    error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                    raise InfraiError(error["code"], error, status)
                if status == 429:
                    time.sleep(2**attempt)
                    continue
                return envelope
            except urllib.error.HTTPError as error:
                envelope = json.loads(error.read().decode("utf-8"))
                if not envelope.get("ok"):
                    detail = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                    if error.code == 429 and attempt < 3:
                        time.sleep(2**attempt)
                        continue
                    raise InfraiError(detail["code"], detail, error.code) from error
                raise
        raise InfraiError("RATE_LIMITED", {"message": "request retry budget exhausted"}, 429)

    def set_routing(self, decision: RoutingDecision) -> dict[str, Any]:
        body: dict[str, Any] = {"capability": decision.capability}
        if decision.exclude:
            body["exclude"] = decision.exclude
        return self.request("PUT", "/v1/account/routing/set", body)

    def create_temporary_key(self, name: str) -> dict[str, Any]:
        return self.request("POST", "/v1/account/keys/create", {"name": name})

    def rotate_temporary_key(self, key_id: str, grace_hours: int) -> dict[str, Any]:
        return self.request("POST", f"/v1/account/keys/rotate/{key_id}", {"grace_hours": grace_hours})

    def revoke_temporary_key(self, key_id: str) -> dict[str, Any]:
        return self.request("DELETE", f"/v1/account/keys/revoke/{key_id}")


def verify_webhook(raw_body: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def client_from_environment() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return InfraiClient(key)
