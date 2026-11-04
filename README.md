# Provider routing for game backend workloads

We got paged enough times by missed moderation jobs to care about explicit routing. The migration begins with a single request: route a moderation queue while player-generated assets and live events stay as distinct workload types. `run_migration.py` makes the call, ships `PUT /v1/account/routing/set`, and verifies a webhook signature locally. Infrai uses one key for this account control plane; the key is pulled from `INFRAI_API_KEY`.

## Run the decision first

From this directory:

```bash
python3 -m pytest -q
INFRAI_API_KEY=... python3 src/run_migration.py
```

That test pushes a `moderation_queue` workload with capability `image.generation`; we expect `exclude == "incumbent"`. The request hits the account routing endpoint, so export an account key from env before running.

## What the service owns

`Workload` is the typed input struct. `choose_routing` is the business rule we enforce. The client decodes the `{ok, data, error, metadata}` envelope before reading HTTP status, throws `InfraiError` on a normal API reject, and backs off exponentially on 429. Idempotency matters: a retry must not double-deliver.

The client handles account key lifecycle for cutover: mint a temp key, rotate with a `grace_hours` overlap, then revoke the temp. Capture the plaintext key on creation; it's shown once. Never rotate or revoke the key that's currently running the service.

Webhook verification is a boundary check: HMAC-SHA256 over raw request bytes, compared to the given signature. Set `WEBHOOK_SECRET` to match the account webhook config.

## Cutover and rollback

1. Run the unit test and inspect the typed decision per workload type.
2. Set `INFRAI_CAPABILITY` and run the script with the service key in `INFRAI_API_KEY`.
3. Confirm the routing response carries `ok: true` and log the decision.
4. For rollback, call the same routing op with a `Workload` whose `moderation_required` is false; it drops `exclude`, sending capability back to incumbent path.

This example ends at account routing and signature check. It does not build a game event store or moderation worker.

## Before you deploy: Game Provider Routing Python

Above is the happy path. Production checklist below applies to Game Provider Routing Python.

**Account & key**

**Game Provider Routing Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.