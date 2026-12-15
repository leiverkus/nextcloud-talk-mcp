# Changelog — nextcloud-talk-core

Published to PyPI as `nextcloud-talk-core` and tagged `core-vX.Y.Z`; SemVer.
The public API is `TalkClient`, `OCSClient`, `Settings`, the models, the errors,
and `permissions_from_flags`. Breaking changes to that surface require a major bump.

## Unreleased

### Documentation

- `wait_for_messages`: `timeout` limits how long Talk waits for a new message,
  not the total duration of the call. Skipping past hidden messages can add
  short follow-up requests. The README and the tool description now say so.

## core-v1.2.1 — 2026-12-15

### Fixed

- `TalkClient.wait_for_messages()` with a short `timeout` (0 or 1 s) could still return `[]` at
  a page of hidden messages: the remaining time rounded down to zero and the
  follow-up poll was skipped. Follow-up polls now always happen; once the
  time is used up they run with `timeout=0`, which Talk answers at once.

## core-v1.2.0 — 2026-12-15

### Fixed

- `TalkClient.wait_for_messages()` no longer gets stuck when Talk answers with
  only hidden messages. Talk then sends an empty list but advances its cursor
  (`X-Chat-Last-Given`); the client discarded the cursor, so the next poll
  read the same page again. It now follows the cursor until a visible message
  arrives or the timeout runs out. The return type is unchanged.
- `repr(Settings)` no longer contains the app password.

### Added

- `TalkClient.wait_for_messages_page()` returns a `MessagePage` with the
  visible messages and Talk's cursor (`last_given`), for callers that track
  the cursor themselves.
- `OCSClient.get_with_headers()` returns the OCS data and the response headers.

## core-v1.1.2 — 2026-12-15

### Fixed

- `TalkClient.wait_for_messages()` with a `timeout` between 31 and 60 seconds failed with
  `OCS error 400`: Talk rejects anything above 30, although its API docs say
  60. The timeout is now capped at 30 seconds, and the description says so.

## core-v1.1.1 — 2026-12-15

### Fixed

- A chat request that Talk answers with `304 Not Modified` returns an empty
  result instead of raising `NextcloudOCSError`. Talk sends it when a
  `wait_for_messages()` long poll times out without new messages, and when
  `read_messages()` finds no messages. `OCSClient` returns `None` for any 304.

## core-v1.1.0 — 2026-12-14

### Fixed

- `TalkClient.edit_message()` returns the edited message. It returned the id and text of
  Talk's "You edited a message" system message, so a follow-up edit or delete
  with the returned id targeted the wrong message.
- `TalkClient.get_reminder()` returns `None` when a message has no reminder, as
  its signature says, instead of raising `NextcloudNotFoundError`. An unknown
  room or message still raises.

### Added

- `NextcloudNotFoundError.reason`: the error code Talk reports for some
  endpoints (e.g. `"message"`, `"reminder"`), or `None`.

## core-v1.0.3 — 2026-12-14

### Fixed

- `TalkClient.wait_for_messages()` no longer marks the conversation as read. Talk moves the
  read marker by default when polling for new messages; the request now sends
  `setReadMarker=0`. Use `mark_as_read` to move the marker explicitly.
- `TalkClient.wait_for_messages()` no longer clears the conversation's chat notifications
  (mentions, replies). The request now sends `markNotificationsAsRead=0`, which
  needs a Talk server with the `chat-keep-notifications` capability.

## core-v1.0.2 — 2026-06-01

No functional changes — version bumped in lockstep with `nextcloud-talk-mcp`
1.0.2 (which fixes its CLI config-error handling) to keep the two packages on
matching version numbers.

## core-v1.0.1 — 2026-06-01

First PyPI release: `pip install nextcloud-talk-core`. Still installable via
Git tag as before; PyPI is now the primary channel.

### Added

- Published to PyPI via Trusted Publishing (OIDC), triggered by GitHub Releases.

### Changed

- Packaging modernised for PEP 639: `license = "MIT"` (SPDX) + `license-files`
  instead of the deprecated `license` table and `License ::` classifier;
  `setuptools>=77`. Added a proper `README.md` (was `readme = "CHANGELOG.md"`).
  Wheels now build without deprecation warnings.

## core-v1.0.0 — 2026-05-30

First stable release. The public API (`TalkClient`, the models, `OCSClient`,
`Settings`, the errors, `permissions_from_flags`) is now a SemVer contract:
breaking changes require a major bump. Consumers (e.g. the polling bridge) can
pin to the `core-v1.0.0` Git tag.

Initial extraction from the `nextcloud-talk-mcp` server into a reusable,
**MCP-free** package, so other consumers (a Talk→OpenCode polling bridge, and
indirectly a Swift menu-bar app) can depend on the same client via a Git tag —
no PyPI.

### Added

- **`OCSClient`** — low-level OCS HTTP client: Basic-Auth via app password,
  `OCS-APIRequest` header, retries with backoff, per-call timeout override,
  and an `app` override for the `files_sharing` endpoint. Maps the OCS
  `meta.statuscode` to typed exceptions; success is `100` or `200 ≤ code < 300`
  (201 Created is success).
- **`TalkClient`** — high-level domain client: one method per Talk operation
  (conversations, messages, read-markers, participants, reactions, reminders,
  file sharing, long-poll). Owns endpoint paths + payloads and returns typed
  models. API versions verified per domain (v4 conversation/participant, v1
  chat/reactions/reminders, files_sharing for attachments).
- **Models** (`models.py`) — `Conversation`, `Message`, `Attachment`,
  `Participant`, `Mention`, `Reaction` dataclasses with `from_api()` parsing;
  snake_case fields as the stable contract.
- **`Settings.from_env()`** — validates `NC_URL` / `NC_USER` /
  `NC_APP_PASSWORD` with clear errors.
- **`permissions_from_flags()`** — builds the attendee permission bitmask from
  named boolean capability flags.
- **Errors** — `NextcloudTalkError` hierarchy (`Auth`, `NotFound`, `OCS`,
  `Config`, `Transport`).
