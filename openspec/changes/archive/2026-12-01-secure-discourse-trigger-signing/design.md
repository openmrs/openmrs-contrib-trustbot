# Design

## Context

Confirmed by reading the current code: `src/api/webhooks.py`'s
`_verify_signature()` computes `hmac.new(secret, raw_body,
hashlib.sha256)` — the signature covers the body and nothing else. For
the Workflow path, `discourse_webhook_route()` reads
`request.headers.get("X-Discourse-Workflow")` and passes it straight to
`discourse_workflow.build_event()` as the event's `name`, used to match
`rules.yaml`'s `type: workflow, name: "..."` triggers. The header is
never covered by the signature, so a captured `(body, signature)` pair
can be resent with any header value and still pass verification.

Every Workflow payload shares the same minimal, author-controlled shape
(`{"username": "...", ...}` — see README.md's "Set up a Discourse
Workflow" and `src/triggers/discourse_workflow.py`'s docstring: "the
Workflow author fully controls the payload shape"), so a body signed
for one workflow name is generally structurally valid for any other —
there's no payload-shape mismatch to accidentally block a relabeled
replay, unlike native webhooks (see below).

There is also no replay-window check today — removed in
`restructure-discourse-triggers` (see its archived design.md's Risks
section) under the explicit rationale that every action is idempotent,
so a replayed request produces no unwanted side effect. That reasoning
holds for a world with only grant rules: replaying an old `trusted`
body just re-confirms an already-granted state. It breaks once a revoke
rule exists for the same user: replaying an old `trusted` body *after* a
legitimate revoke silently restores access, which is very much an
unwanted side effect. This change explicitly supersedes that prior
decision for the Workflow path.

## Goals / Non-Goals

**Goals:**
- Make a captured, validly-signed Workflow request unusable either (a)
  under a different workflow name, or (b) after a short window of time.
- Close the dormant `user_promoted`-fires-on-any-promotion trap before
  it's sprung.
- Stop DEBUG logs from handing out the exact material needed to exploit
  (a).

**Non-Goals:**
- Changing anything about native Discourse webhooks' signature scheme —
  Discourse computes that payload and signature entirely on its own
  servers; this project cannot add a project-controlled field to what
  Discourse signs. See "Native webhooks: accepted residual exposure"
  below for why this is a deliberate scope boundary, not an oversight.
- A general request-replay/idempotency-key framework. The fix is scoped
  to the two fields this specific gap needs (`workflow`,
  `timestamp`), not a reusable abstraction — nothing else in this
  project currently needs one.
- Re-adding the old `DISCOURSE_REPLAY_WINDOW_SECONDS` environment
  variable. The replay window is now a `config.yaml` value
  (`discourse.replay_window_seconds`), not a secret, consistent with
  how this project already treats other non-secret tunables (e.g.
  `rate_limiting.*.window_seconds`).

## Decisions

### Bind the workflow name into the signed body's content, not the HMAC construction
Two ways to make the name tamper-evident: (a) change what bytes get
signed (e.g. `hmac(secret, name.encode() + b"." + body)`), or (b) keep
signing just the body as today, but require the body itself to carry a
`workflow` field and cross-check it against the header after
verification.

Chose (b). It requires zero change to the cryptographic construction in
`_verify_signature()` (lower risk of a subtle signing-order bug), and
the Workflow author already fully controls the payload shape via their
own Code step — adding one more field to that JSON object is a small,
mechanical edit to a script the operator already owns and already
edited to compute the signature in the first place. (a) would also
work, but would require the Code step to compute a *different* kind of
input (concatenating header value and body) rather than just adding a
JSON field to a payload it already builds — a less natural edit for
whoever maintains that Workflow.

### Reuse the pre-`restructure-discourse-triggers` timestamp/replay-window pattern
Before `restructure-discourse-triggers` (commit `bb57d82`), the service
already had this exact mechanism: a required `timestamp` field in the
payload, `_is_within_replay_window(timestamp, window_seconds)` checked
against a configured window. That code was removed when the trigger
model was generalized, but the pattern is directly reusable here (same
ISO 8601 parsing, same window-comparison shape) — this change
reintroduces it, scoped to the Workflow path, as a `config.yaml` value
rather than the old env var (see Non-Goals).

### `user_promoted` below the threshold is "no match," not an error
Initially drafted this as an HTTP 400 rejection, mirroring the existing
"payload can't resolve a target → 400" pattern for a missing username.
Rejected that: a TL0→TL1 promotion is a completely normal, frequent
Discourse event — treating it as an *error* would mean every ordinary
promotion among non-trusted users produces a loud 400 in the logs,
which is both noisy and semantically wrong (nothing is malformed; the
event just doesn't meet this rule's intended threshold). Instead,
`_parse_user_promoted()` returns `None` when `trust_level` is below the
configured minimum, and `build_event()` treats a parser returning
`None` the same as an unregistered event name: HTTP 200, no action —
this requires widening `PAYLOAD_PARSERS`' value type from
`Callable[[dict], tuple[str, dict]]` to
`Callable[[dict], tuple[str, dict] | None]`, and `build_event()` to
check for that `None` the same way it already checks
`PAYLOAD_PARSERS.get(event_name) is None`.

### Native webhooks: accepted residual exposure
Discourse's native webhook delivery computes the entire payload *and*
signature on Discourse's own servers, using whatever secret was entered
in Discourse's webhook admin UI — this project has no hook into that
process and cannot add a `event_name`-equivalent field to what gets
signed. In principle, a captured native webhook body could still be
replayed under a *different* `X-Discourse-Event` header value, the same
way the Workflow path could before this change — but confirmed by
reading `src/triggers/discourse_webhook.py`'s parsers: `user_promoted`'s
payload nests the username under `payload["user_promoted"]["username"]`,
while the badge parsers look for a top-level `payload["username"]` or
`payload["user_badge"]["username"]` — different enough shapes that a
captured `user_promoted` body generally won't parse as a badge event or
vice versa. This is incidental protection from Discourse's own payload
design, not a guarantee, and is documented here as an accepted,
Discourse-side limitation rather than silently left unaddressed. The
DEBUG-log redaction fix in this same change (`X-Discourse-Event-Signature`
added to `REDACTED_HEADER_NAMES`) is the practical mitigation available
for this path.

## Risks / Trade-offs

- **BREAKING for existing Workflow deployments** → Every live Discourse
  Workflow's Code step must be updated to add `workflow` and
  `timestamp` to its payload before this deploys, or every Workflow
  request will start failing with HTTP 400. Mitigation: this is called
  out explicitly in proposal.md and README.md's updated setup
  instructions; the Migration Plan below sequences the Discourse-side
  edit before the code deploys.
- **Clock skew between Discourse (or wherever the Code step runs) and
  this service could reject legitimate requests** → Mitigated by making
  the window configurable (`discourse.replay_window_seconds`, default
  300 seconds) rather than hardcoded tight; an operator seeing
  unexpected 400s from clock skew can widen it.
- **The native webhook path's residual header-forgery exposure is
  genuinely unfixed by this change** → Accepted per the Non-Goals above;
  revisit only if Discourse ever adds a way to include custom signed
  fields in native webhook payloads (unlikely, out of this project's
  control).

## Migration Plan

Step 1 can safely happen well ahead of step 2, with no coordination
window needed between them: the current code ignores unrecognized
payload fields entirely (confirmed — `discourse_workflow.py`'s
`build_event()` only reads `payload["username"]`; everything else
passes through unused), so adding `workflow`/`timestamp` to a live
Workflow's payload today has zero effect until the new code ships to
read and enforce them.

1. Update the live Discourse Workflow's Code step to add `workflow`
   (matching whatever its own `X-Discourse-Workflow` header is set to)
   and `timestamp` (current time, ISO 8601) to the JSON payload before
   computing the signature — per README.md's updated instructions. Can
   be done any time before this change is deployed, independently.
2. Deploy this change's code.
3. Set `discourse.replay_window_seconds` in `config.yaml` if the default
   (300) isn't suitable (has a default, so this step is optional).
4. No `rules.yaml` changes needed — `workflow`/`timestamp` are
   payload-level, not trigger-matching fields; existing `type: workflow`
   rules are unaffected.

Rollback: revert the code deploy; the Workflow's Code step can keep
sending the extra fields harmlessly (unused by the prior code), so no
Discourse-side rollback is needed.
