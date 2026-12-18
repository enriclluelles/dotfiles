---
name: grafana
description: Use for factorial-agent (One) traces, span metrics and Grafana alert state in Factorial's Grafana Cloud (factorial.grafana.net) - Tempo TraceQL searches (errors by out.host, slow client spans, a trace by id), PromQL over Mimir (traces_spanmetrics_* call rate and p95 by host or cell, kube metrics), and the state of Grafana-managed alert rules that post to #alerts-factorial-agent. Read-only, from the terminal with curl. Since 18 Dec 2026 factorial-agent production traces go only to Grafana, so Datadog APM / `pup traces` is blind for them; logs, factorial_agent.* custom metrics and Azure metrics stay in Datadog.
---

# Grafana Cloud (factorial-agent traces, span metrics, alerts)

Read-only HTTP API calls with `curl` + `jq`. No CLI to install. Never create, edit or silence
anything in Grafana (rules and dashboards are managed by Terraform in factorial-infrastructure,
`terraform/grafana/`).

> **Status:** every example below is **UNTESTED** until a token exists (see Auth). Whoever first
> runs one against the real API: fix it if needed and drop its `UNTESTED` tag.

## What lives where

| Need | Where |
|---|---|
| factorial-agent prod traces (glob01, eu2, eu3, eu4) | Grafana Tempo, `grafanacloud-traces`. Tail-sampled: all errors, all spans > 2 s, 10% of the rest |
| Span counts and latency (100% of spans, made before sampling) | Mimir, `grafanacloud-prom`: `traces_spanmetrics_calls_total`, `traces_spanmetrics_latency_bucket` |
| k8s metrics, factorial_agent_* statsd copy | Mimir, `grafanacloud-prom` |
| Logs (also in Grafana Loki `grafanacloud-logs`, but Datadog is the habit) | Datadog (`datadog` skill) |
| factorial_agent.* custom metrics, Azure metrics, other monitors | Datadog |
| Alert rules for factorial-agent | Grafana folder "factorial-agent alerts", group `factorial-agent-production`; source `factorial-infrastructure/terraform/grafana/alerting/rules/factorial-agent/production.yaml` |

Cells by `k8s_cluster_name`: glob01 `aws-prod-eucentral1-glob01-.*`, Azure `azure-prod-gwc-eu[234]-.*`.
`service="factorial-agent"`. HTTP client spans are named by method only (`GET|POST|...`); pg
spans carry their SQL as the name, so filter `span_name=~"GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS"`
for outbound HTTP.

## Auth

Needs a Grafana **service account token** (`glsa_...`) with role **Viewer** on the
factorial.grafana.net stack. Viewer can read dashboards, query datasources and read alert rules
and their state; it cannot change anything.

```bash
export GRAFANA_URL=https://factorial.grafana.net
export GRAFANA_TOKEN="${GRAFANA_TOKEN:-$(cat ~/.config/grafana/token 2>/dev/null)}"
g() { curl -sS -H "Authorization: Bearer $GRAFANA_TOKEN" "$GRAFANA_URL$1" "${@:2}"; }
g /api/user | jq '{login, orgId}'        # smoke test; 401 = bad/expired token
```

Token storage: Bitwarden item **"Grafana Cloud factorial - agents read-only token"** is the source
of truth; a copy lives at `~/.config/grafana/token` (mode 600, not in chezmoi) on the Mac and on
central so agents can read it without unlocking Bitwarden. Env var: `GRAFANA_TOKEN`.

Restore the local copy: `bw get password "Grafana Cloud factorial - agents read-only token" > ~/.config/grafana/token && chmod 600 ~/.config/grafana/token`.

Alternative without a token: the claude.ai **Grafana Cloud** connector (`mcp__claude_ai_Grafana_Cloud__*`,
OAuth sign-in as Enric) when it is signed in. The curl path works in every agent and on central.

## Tempo: TraceQL

Search goes through the datasource proxy to Tempo's API. Times are unix seconds.

```bash
TEMPO=/api/datasources/proxy/uid/grafanacloud-traces
now=$(date +%s); from=$((now-3600))

# UNTESTED - errored factorial-agent client spans, last hour
g "$TEMPO/api/search" -G \
  --data-urlencode 'q={resource.service.name="factorial-agent" && kind=client && status=error}' \
  --data-urlencode "start=$from" --data-urlencode "end=$now" --data-urlencode limit=50 \
  | jq '.traces[] | {traceID, rootTraceName, durationMs}'

# UNTESTED - error count by out.host (TraceQL metrics; Tempo needs metrics-generator/local blocks enabled)
g "$TEMPO/api/metrics/query_range" -G \
  --data-urlencode 'q={resource.service.name="factorial-agent" && kind=client && status=error} | count_over_time() by (span.out.host)' \
  --data-urlencode "start=$from" --data-urlencode "end=$now" --data-urlencode step=5m \
  | jq '.series[] | {host: .labels, total: ([.samples[].value|tonumber]|add)}'
# Fallback if metrics queries are off: search with spss and group client-side:
g "$TEMPO/api/search" -G \
  --data-urlencode 'q={resource.service.name="factorial-agent" && kind=client && status=error} | select(span.out.host)' \
  --data-urlencode "start=$from" --data-urlencode "end=$now" --data-urlencode limit=500 --data-urlencode spss=10 \
  | jq -r '.traces[].spanSets[]?.spans[]?.attributes[]? | select(.key=="out.host") | .value.stringValue' | sort | uniq -c | sort -rn

# UNTESTED - slow outbound calls (> 5 s) on one cell, e.g. Azure OpenAI stalls
g "$TEMPO/api/search" -G \
  --data-urlencode 'q={resource.service.name="factorial-agent" && kind=client && duration > 5s && resource.k8s.cluster.name=~"azure-prod-gwc-eu2-.*"} | select(span.out.host, span.http.status_code)' \
  --data-urlencode "start=$from" --data-urlencode "end=$now" --data-urlencode limit=50 --data-urlencode spss=5 \
  | jq '.traces[] | {traceID, rootTraceName, durationMs, spans: [.spanSets[]?.spans[]? | {durationNanos, attrs: [.attributes[]? | {(.key): (.value|to_entries[0].value)}] | add}]}'

# UNTESTED - one trace by id (v2 returns OTLP JSON)
g "$TEMPO/api/v2/traces/<trace-id>" | jq '[.trace.resourceSpans[].scopeSpans[].spans[] | {name, kind, start: .startTimeUnixNano, dur_ms: (((.endTimeUnixNano|tonumber)-(.startTimeUnixNano|tonumber))/1e6), status}]'
```

Attribute names: spans come from dd-trace exported over OTLP, so Datadog tag names survive as
span attributes (`out.host`, `http.status_code`, `http.url`, `error.message`, `error.type`). If a
query returns nothing, list what exists first:

```bash
# UNTESTED
g "$TEMPO/api/v2/search/tags?scope=span" | jq '.scopes[].tags' | head -80
g "$TEMPO/api/v2/search/tag/span.out.host/values" | jq '.tagValues[].value'
```

Sampling caveat: only errors, > 2 s and 10% of the rest are kept. Counts from Tempo undercount
normal traffic; use span metrics for rates and percentiles, Tempo for examples and root causes.

## Mimir: PromQL over span metrics

```bash
PROM=/api/datasources/proxy/uid/grafanacloud-prom
q() { g "$PROM/api/v1/query" -G --data-urlencode "query=$1" | jq '.data.result[] | {m: .metric, v: .value[1]}'; }
qr() { g "$PROM/api/v1/query_range" -G --data-urlencode "query=$1" --data-urlencode "start=$(( $(date +%s) - ${2:-3600} ))" --data-urlencode "end=$(date +%s)" --data-urlencode step=${3:-60}; }
HTTP='service="factorial-agent", span_kind="SPAN_KIND_CLIENT", span_name=~"GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS"'
PROD='k8s_cluster_name=~"aws-prod-eucentral1-glob01-.*|azure-prod-gwc-eu[234]-.*"'

# UNTESTED - outbound HTTP calls/s per cell
q "sum by (k8s_cluster_name) (rate(traces_spanmetrics_calls_total{$HTTP, $PROD}[5m]))"

# UNTESTED - error share per cell
q "sum by (k8s_cluster_name) (rate(traces_spanmetrics_calls_total{$HTTP, $PROD, status_code=\"STATUS_CODE_ERROR\"}[5m])) / sum by (k8s_cluster_name) (rate(traces_spanmetrics_calls_total{$HTTP, $PROD}[5m]))"

# UNTESTED - p95 latency (s) per cell; same reading as the P95 alert, without its 15m average
q "histogram_quantile(0.95, sum by (k8s_cluster_name, le) (rate(traces_spanmetrics_latency_bucket{$HTTP, $PROD}[5m])))"

# UNTESTED - p95 by host: only works if span metrics carry a host dimension; check first
g "$PROM/api/v1/labels" -G --data-urlencode 'match[]=traces_spanmetrics_calls_total{service="factorial-agent"}' | jq .data
q "histogram_quantile(0.95, sum by (k8s_cluster_name, server_address, le) (rate(traces_spanmetrics_latency_bucket{$HTTP, $PROD}[5m])))"
```

If there is no host label on span metrics, get per-host latency from Tempo (`select(span.out.host)`
on slow spans) instead. Histogram may be native: if `_bucket` returns nothing, drop the suffix and `le`.

## Alert rule state

```bash
# UNTESTED - state of every factorial-agent rule (Prometheus-style rules API, Grafana-managed)
g "/api/prometheus/grafana/api/v1/rules" \
  | jq '.data.groups[] | select(.name|test("factorial-agent")) | .rules[] | {name, state, health, lastEvaluation, alerts: [.alerts[]? | {state, labels: .labels.k8s_cluster_name, value, activeAt}]}'

# UNTESTED - only what is firing right now (Alertmanager view)
g "/api/alertmanager/grafana/api/v2/alerts?active=true&silenced=false" \
  | jq '.[] | select(.labels.service=="factorial-agent") | {alertname: .labels.alertname, cell: .labels.k8s_cluster_name, startsAt, summary: .annotations.summary}'
```

Rules post to #alerts-factorial-agent (trace rules: traffic drop, P95 latency warning/critical,
backend 401 share; the P95 critical and 401 critical page PagerDuty) or to #tmp-grafana-incidents
(shadow copies of Datadog monitors). To read why a rule exists or its threshold, read the YAML in
factorial-infrastructure rather than the API.

## Other useful reads

```bash
g "/api/search?query=factorial-agent&type=dash-db" | jq '.[] | {title, url}'   # dashboards
g "/api/datasources" | jq '.[] | {name, uid, type}'                            # datasource uids
```

## Mistakes

| Mistake | Fix |
|---|---|
| `pup traces` / Datadog spans for factorial-agent prod after 18 Dec 2026 | Empty: use Tempo here |
| Counting requests from Tempo | Tail-sampled; count with span metrics |
| Trying to fix a rule in the UI | Rules are Terraform; change `terraform/grafana/alerting/rules/` via PR |
| 403 on a query | Token is Viewer: anything that writes is refused by design |
