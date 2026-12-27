# observability: alerts that start `crash-fix`

Alerts from Sentry, Datadog, Grafana and Cloudflare reach `caffeine-event` as webhooks. Each one that fires starts `crash-fix`. That pipeline reproduces the crash as a failing test, fixes it, has the fix reviewed and opens a pull request that waits in your inbox. An alert with no stack trace, or with a stack trace that names no file of the repository, ends at the first step at no cost.

Run `crash-fix` by hand on real alerts until its pull requests are right before you connect a vendor. See [Mindset](https://doc.getcaffeine.dev/docs/mindset).

| File | What it is |
|---|---|
| `triggers.yaml` | One webhook trigger per vendor: `auth`, `validate`, `filter`, `key`, `fields` |
| `events/*.json` | A sample body per vendor, firing and resolved, written from each vendor's documented format |
| `pipelines/crash-fix.yaml` | The alert, then reproduce, fix, review, pull request |
| `checks/incident.sh` | Writes `.agent/INCIDENT.md` from any of the four, and the gate (exit 78) |
| `checks/red.sh`, `checks/green.sh` | The proofs: the test fails before the fix and passes after it, unchanged |

## Install

```bash
caffeine pack add https://github.com/getcaffeine/packs --subdir observability
cp ~/.caffeine/packs/observability/triggers.yaml ~/.caffeine/triggers.yaml   # or merge it into yours
```

In `~/.caffeine/workspace.yaml`, a git target named `project` (the triggers' `targets:`) that lists `crash-fix`:

```yaml
targets:
  - name: project
    git: git@github.com:owner/name.git
    pipelines: [crash-fix]
    context: { check_cmd: "cargo clippy --all-targets -- -D warnings && cargo test -q" }
```

## Point each vendor at caffeine-event

`caffeine-event` listens on `127.0.0.1:8787`. Put it behind a reverse proxy or a tunnel that does TLS, then give each vendor `https://<your host>/hooks/<vendor>`. Each secret is read from an environment variable, never from a file. `caffeine-event install` does not copy the secrets, so give them to the service yourself.

| Vendor | Where | How it proves the request | Secret |
|---|---|---|---|
| Sentry | Settings → Developer Settings → Custom Integrations: an internal integration with webhook URL `/hooks/sentry` and "Alert Rule Action" on. Then an issue alert rule that sends to it. | HMAC-SHA256 of the body, hex, in `Sentry-Hook-Signature` | The integration's **Client Secret** in `SENTRY_HOOK_SECRET` |
| Grafana 12+ | Alerting → Contact points → Webhook, URL `/hooks/grafana`, **HMAC signature** on, default header, **no timestamp header** | HMAC-SHA256 of the body, hex, in `X-Grafana-Alerting-Signature` | The same random value in the contact point and in `GRAFANA_HOOK_SECRET` |
| Datadog | Integrations → Webhooks: URL `/hooks/datadog`, the payload and custom header below. Then `@webhook-<name>` in a monitor's message. | **No signature**: a shared secret in the header `X-Caffeine-Token` | A random value in the header and in `DATADOG_HOOK_SECRET` |
| Cloudflare | Notifications → Destinations → Webhooks, URL `/hooks/cloudflare` (port 443), with a secret. Then a notification that uses it. | **No signature**: Cloudflare sends the secret as it is in `cf-webhook-auth` | The same random value in Cloudflare and in `CLOUDFLARE_HOOK_SECRET` |

Datadog and Cloudflare do not sign their webhooks. A shared secret proves who sent a request only while nobody else has seen it, and it does nothing for the body. Use a long random value (`openssl rand -hex 32`), serve over TLS only, and rotate the secret if it leaks. Grafana before 12 has no HMAC: give it an extra header `X-Caffeine-Token` and change its trigger to `auth: { token: X-Caffeine-Token }`.

The Datadog payload (Datadog has no default body; these are its template variables):

```json
{
  "id": "$ID",
  "alert_id": "$ALERT_ID",
  "alert_cycle_key": "$ALERT_CYCLE_KEY",
  "transition": "$ALERT_TRANSITION",
  "priority": "$ALERT_PRIORITY",
  "title": "$EVENT_TITLE",
  "message": "$EVENT_MSG",
  "link": "$LINK",
  "tags": "$TAGS",
  "hostname": "$HOSTNAME",
  "date": "$DATE"
}
```

Custom headers: `{"X-Caffeine-Token": "<the value of DATADOG_HOOK_SECRET>"}`. Put the stack trace in the monitor's message (Error Tracking monitors carry it), or the run stops at its first step.

## What runs, and what does not

| Vendor | Starts a run | Passes (202, nothing runs) | Dedup key |
|---|---|---|---|
| Sentry | an issue alert (`action: triggered`, with `data.event`) | issue updates: `resolved`, `assigned`, `archived`… | the issue id |
| Datadog | `Triggered`, `Re-Triggered` | `Recovered`, `Warn`, `No Data`… | `$ALERT_CYCLE_KEY`, one alert from trigger to recovery |
| Grafana | `status: firing` | `status: resolved` | the first firing alert's `fingerprint` |
| Cloudflare | anything but an end | `alert_event: ALERT_STATE_EVENT_END` | `alert_correlation_id` |

A key is remembered for `dedup_for` (7 days): a vendor that repeats a firing alert does not start a second run.

## Try it locally

No vendor and no network needed. Run these from the installed pack (`cd ~/.caffeine/packs/observability`). `test` shows what each expression gives and queues nothing:

```bash
caffeine-event check
caffeine-event test sentry --body events/sentry-issue-alert.json
caffeine-event test sentry --body events/sentry-issue-resolved.json   # ignored (202)
caffeine-event test datadog --body events/datadog-triggered.json
caffeine-event test grafana --body events/grafana-firing.json
caffeine-event test cloudflare --body events/cloudflare-start.json
```

Over HTTP, with the signature Sentry would send:

```bash
body=events/sentry-issue-alert.json
sig=$(openssl dgst -sha256 -hmac "$SENTRY_HOOK_SECRET" -hex < "$body" | sed 's/.* //')
curl -s -H "Sentry-Hook-Signature: $sig" -H 'Content-Type: application/json' --data-binary @"$body" http://127.0.0.1:8787/hooks/sentry
```

The pipeline, by hand, on an event file (what `caffeine-event` writes is the vendor's body in `payload`):

```bash
jq '{trigger: "sentry", kind: "webhook", key: "sentry:1170820242", payload: .}' events/sentry-issue-alert.json > /tmp/event.json
caffeine run crash-fix project --event /tmp/event.json -n
```
