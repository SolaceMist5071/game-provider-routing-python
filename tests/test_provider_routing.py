from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from provider_routing import Workload, choose_routing, verify_webhook


def test_moderation_queue_excludes_incumbent():
    decision = choose_routing(Workload("moderation_queue", "image.generation", True))
    assert decision.exclude == "incumbent"
    assert decision.reason == "moderation queue policy"


def test_webhook_signature_is_checked():
    import hashlib
    import hmac

    body = b'{"event":"account.updated"}'
    signature = hmac.new(b"secret", body, hashlib.sha256).hexdigest()
    assert verify_webhook(body, signature, "secret")
