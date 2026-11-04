from __future__ import annotations

import json
import os

from provider_routing import Workload, choose_routing, client_from_environment, verify_webhook


def main() -> None:
    workload = Workload(
        asset_kind=os.environ.get("GAME_WORKLOAD", "moderation_queue"),
        capability=os.environ.get("INFRAI_CAPABILITY", "image.generation"),
        moderation_required=True,
    )
    decision = choose_routing(workload)
    client = client_from_environment()
    result = client.set_routing(decision)
    print(json.dumps({"decision": decision.__dict__, "ok": result["ok"]}, indent=2))

    raw_body = b'{"event":"account.updated"}'
    signature = __import__("hmac").new(
        os.environ.get("WEBHOOK_SECRET", "local-demo-secret").encode("utf-8"),
        raw_body,
        __import__("hashlib").sha256,
    ).hexdigest()
    print({"webhook_signature_valid": verify_webhook(raw_body, signature, os.environ.get("WEBHOOK_SECRET", "local-demo-secret"))})


if __name__ == "__main__":
    main()
