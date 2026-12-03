# Design

## Context

Confirmed by reading the code and by direct experiment: the one
confirmed, live-exploitable vulnerability in this service is an
SSRF/path-traversal via `/trust-status`. `src/integrations/discourse.py`'s
`get_trust_level()` calls pydiscourse's `DiscourseClient.user(username)`,
which builds the request path as `f"/users/{username}.json"` and then
(in `pydiscourse`'s `_request()`) does `url = self.host + path` — plain
string concatenation. `requests.Request('GET', 'https://talk.openmrs.org/users/../admin/users/list/active.json').prepare().url`
resolves to `'https://talk.openmrs.org/admin/users/list/active.json'`
— confirmed `requests` normalizes `..` dot-segments before sending.
Nothing between the Slack command and that call validates the
argument at all today (`src/integrations/slack.py`'s
`_handle_trust_status()` just does `.strip()`).

The same unvalidated value also enters three other places with no
check at all beyond `.strip()` or field presence: `src/triggers/slack.py`'s
`build_trust_event()`/`build_revoke_event()`, and
`src/triggers/discourse_workflow.py`/`discourse_webhook.py`'s
`build_event()`s, where a Discourse Workflow payload with
`"username": ""` passes the only check that exists (field presence,
not non-emptiness).

## Goals / Non-Goals

**Goals:**
- Close the confirmed `/trust-status` SSRF.
- Close it the same way at every other OpenMRS ID entry point, not
  just the one with a confirmed exploit, since all four share the same
  "no validation beyond `.strip()`" problem.
- Fix the audit-log case-fragmentation and Slack-markup-injection
  findings as a natural consequence of the same fix, not as separate
  work.

**Non-Goals:**
- A `TriggerEvent`-level (Pydantic field) validator. The validation
  boundary stays at the trigger-building layer (`build_trust_event()`,
  `build_revoke_event()`, the two Discourse `build_event()`s) and the
  one inline Slack handler (`_handle_trust_status()`), consistent with
  how this project already validates at construction rather than via
  a model validator (e.g. the channel-restriction check already lives
  in the same builders, not in `TriggerEvent`).
- Validating `/trust-activity`'s `<n>` argument — that's a count, not
  an OpenMRS ID, already validated by its own
  `_trust_activity_argument_is_valid()`.

## Decisions

### One pure function, not a per-call-site regex
`src/validation.py`'s `normalize_openmrs_id(raw: str) -> str | None`:
strip whitespace, match `^[A-Za-z0-9._-]{1,64}$`, lowercase, return
`None` on no match. A single shared implementation means the four
entry points can't drift out of sync with each other the way four
independent regexes eventually would.

### The length bound (64) is my own default, not specified
The user confirmed the character set ("alphanumeric plus `. _ -`
only") but not a length. 64 is a generous, conventional username
length limit (well above any real OpenMRS ID) chosen only to give the
regex a bound rather than allowing unbounded input; it's not load-bearing
for the security fix (the character-set restriction is what matters)
and can be changed later with no other design impact if it's wrong.

### Validate once in each `build_event()`, not inside every payload parser
`discourse_webhook.py` has two parsers (`_parse_user_promoted`,
`_parse_user_badge_event`) that each resolve a raw `username` from a
different payload shape. Rather than duplicating the
`normalize_openmrs_id()` call inside each parser, `build_event()`
calls it once on whichever string either parser returned, right before
constructing the `TriggerEvent` — the same approach applies to
`discourse_workflow.py`'s single `build_event()`. This means any
future third parser gets the validation for free, with no risk of a
new parser forgetting to call it.

### Slack commands blank the value out; Discourse triggers raise
Chosen to match each path's existing convention exactly, not to
introduce a third style:
- `build_trust_event()`/`build_revoke_event()`: `openmrs_id =
  normalize_openmrs_id(raw) or ""`. The existing downstream check
  (`if not event.openmrs_id: respond("Usage: ...")`) in
  `_handle_trust`/`_handle_revoke` already treats blank as "show the
  usage hint" — reusing it for "invalid" costs nothing and avoids
  inventing a second message that would also leak the exact validation
  pattern to anyone probing it.
- `_handle_trust_status()`: identical pattern against its own existing
  `if not openmrs_id: respond("Usage: ...")` check.
- `discourse_workflow.py`/`discourse_webhook.py`'s `build_event()`s:
  `raise ValueError(...)` on an invalid (or blank) result — matching
  the existing "fail loudly, HTTP 400" convention already used for a
  missing `username` field. A Discourse-triggered event has no
  "usage hint" concept; HTTP 400 is the existing equivalent.

### The `/trust-status` ack-time check needs an explicit fix; the other two don't
`add-slack-command-echo-visibility` (already archived) added, inside
`create_slack_app()`, an ack-time visibility check per command so the
immediate acknowledgment and the eventual response agree on
`response_type`. For `/trust` and `/trust-revoke`, that check already
calls `build_trust_event()`/`build_revoke_event()` a second time and
tests `event.openmrs_id` truthiness — since this change makes those
same builders blank out `openmrs_id` on invalid input, those two
checks become correct automatically, no code change needed. But
`/trust-status` has no builder; its ack-time check is the inline
`argument_ok = bool((command.get("text") or "").strip())` — this
*must* change to `argument_ok = normalize_openmrs_id((command.get("text")
or "").strip()) is not None`, or a non-blank-but-invalid argument
would get an in-channel ack while its eventual response is the
ephemeral usage hint, reintroducing the exact mismatch that change was
built to prevent. Easy to miss since it's a separate code path from
`_handle_trust_status()` itself, reached only from
`create_slack_app()`.

## Risks / Trade-offs

- **A real OpenMRS ID the character-set assumption doesn't cover would
  now be rejected** → The user confirmed the allow-list explicitly
  after being shown the alternative (a looser deny-list that doesn't
  need to guess the real format); if this turns out wrong in
  production, the fix is loosening one regex in one file, not a
  structural change.
- **Lowercasing changes what `/trust ALICE` displays and audits as**
  → Deliberate; confirmed Keycloak's own lookup already resolves
  `ALICE`/`Alice`/`alice` to the same account (via `python-keycloak`'s
  client-side `.lower()` before an exact-match query), so this doesn't
  change which account anything acts on — only makes this service's
  own records consistent with what Keycloak already does internally.
- **Four call sites to touch means four chances to apply the fix
  inconsistently** → Mitigated by the single shared
  `normalize_openmrs_id()` function; each call site differs only in
  what it does with a `None` result, not in the validation logic
  itself.
