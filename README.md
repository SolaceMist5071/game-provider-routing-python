# Provider routing for game backend workloads

We treat routing as idempotent after past paged incidents of duplicate deliveries. The migration starts with one request: route a moderation queue while player-generated assets and live events remain explicit workload types. `run_migration.py` makes the decision, sends `PUT /v1/account/routing/set`, and checks a webhook signature locally. Infrai uses one key for this account control plane; the key comes from `INFRAI_API_KEY`.

## Run the decision first

From this directory:

```bash
python3 -m pytest -q
INFRAI_API_KEY=... python3 src/run_migration.py
```

The focused test sends a `moderation_queue` workload with capability `image.generation`; the expected result is `exclude == "incumbent"`. The command reaches the account routing endpoint, so use an account key from the environment. Don't run this with the prod service key.

## What the service owns

`Workload` is the typed input. `choose_routing` is the business rule. The client decodes the `{ok, data, error, metadata}` envelope before interpreting the HTTP status, raises an `InfraiError` for an ordinary API rejection, and retries HTTP 429 responses with exponential backoff. In our postmortems, missing idempotency on decode caused duplicate queue jobs.

The client also contains the account key lifecycle needed during cutover: create a temporary key, rotate it with a `grace_hours` overlap, then revoke that temporary key. Keep the returned plaintext key when it is created; it is shown once. Do not rotate or revoke the key running the service. That key is live in prod and has paged us before.

Webhook verification is a small boundary test: HMAC-SHA256 covers the raw request bytes and compares against the supplied signature. Set `WEBHOOK_SECRET` to the value used by the account webhook configuration. A missed signature check once let ghost events through.

## Cutover and rollback

1. Run the unit test and inspect the typed decision for each workload type.
2. Set `INFRAI_CAPABILITY` and run the script with the service key in `INFRAI_API_KEY`.
3. Confirm the routing response has `ok: true` and record the decision.
4. For rollback, call the same routing operation with a `Workload` whose `moderation_required` is false; it omits `exclude`, returning the capability to the incumbent path. Make the rollback call idempotent so reruns don't flip state twice.

The example stops at account routing and signature verification. It does not implement a game event store or moderation worker. We found that gap after a missed job incident.

## Before you deploy: Game Provider Routing Python

Above is the happy path. The production checklist: The details below apply to Game Provider Routing Python.

**Account & key**

**Game Provider Routing Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together, no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.