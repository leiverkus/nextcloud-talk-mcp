# Nextcloud Talk MCP

[![CI](https://github.com/leiverkus/nextcloud-talk-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/leiverkus/nextcloud-talk-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%E2%80%933.13-blue.svg)](packages/nextcloud-talk-mcp/pyproject.toml)

**An MCP server for Nextcloud Talk (Spreed) — 24 tools covering conversations, messages, participants, reactions, reminders, and file sharing, straight from your agent.**

The established Nextcloud MCP servers ([cbcoutinho](https://github.com/cbcoutinho/nextcloud-mcp-server), [No-Smoke](https://github.com/No-Smoke/nextcloud-mcp), [hithereiamaliff](https://github.com/hithereiamaliff/nextcloud-mcp)) cover Notes, Calendar, Contacts, Tables, and WebDAV — **but not Talk**. This project fills that gap: it wraps the Talk/Spreed OCS API as MCP tools, primarily for use with Claude Desktop on macOS.

## Repository layout

This is a monorepo with two packages under `packages/`:

| Package | What it is |
|---|---|
| [`nextcloud-talk-core`](packages/nextcloud-talk-core) | The reusable, **MCP-free** OCS client: `TalkClient`, typed models, `OCSClient`, config, errors. On PyPI as `nextcloud-talk-core` — other projects (e.g. a polling bridge) depend on it directly. |
| [`nextcloud-talk-mcp`](packages/nextcloud-talk-mcp) | The MCP server — a thin wrapper that exposes `TalkClient` as MCP tools. |

The MCP server is the focus of this README; for embedding the client in your own Python code, see [`nextcloud-talk-core`](packages/nextcloud-talk-core) and the snippet under [Using the core directly](#using-the-core-directly).

Auth is via a Nextcloud **app password** (Basic Auth), which works even on SSO/SAML instances with two-factor authentication — the app password bypasses the identity provider server-side, so no interactive login or second factor is needed for API access.

## Tools

### Chat

| Tool | Kind | Description |
|---|---|---|
| `list_conversations()` | read | List all Talk conversations (rooms) the user is part of — `token`, `name`, `type`, `unread`, `lastMessage`. |
| `read_messages(token, limit=30)` | read | Read the most recent messages in a conversation. Each message includes an `attachments` list (shared files, with name/path/mimetype/size where available). |
| `wait_for_messages(token, last_known_message_id, limit=100, timeout=30)` | read | Long-poll for NEW messages after a given message id. `timeout` (max 30) limits how long Talk waits for a new message; skipping past messages hidden from you can add a few short follow-up requests. |
| `list_mentions(token, limit=20)` | read | List users/rooms that can be `@`-mentioned in a conversation (autocomplete candidates). |
| `send_message(token, message, reply_to=None)` | **write** | Send a message, optionally as a reply to a message id. |
| `edit_message(token, message_id, message)` | **write** | Edit an existing message (needs `edit-messages` capability). |
| `delete_message(token, message_id)` | **destructive** | Delete a message for ALL participants. Cannot be undone. |
| `mark_as_read(token, last_read_message=None)` | **write** | Mark a conversation as read (optionally up to a message id). |
| `mark_as_unread(token)` | **write** | Mark a conversation as unread. |
| `share_file_to_conversation(token, path, caption=None)` | **write** | Share an existing Nextcloud file (WebDAV `path`) into a conversation. Does not upload — the file must already exist. |

### Reactions

| Tool | Kind | Description |
|---|---|---|
| `list_reactions(token, message_id, reaction=None)` | read | List reactions on a message, keyed by emoji. |
| `add_reaction(token, message_id, reaction)` | **write** | Add an emoji reaction to a message. |
| `remove_reaction(token, message_id, reaction)` | **write** | Remove your emoji reaction from a message. |

### Reminders

| Tool | Kind | Description |
|---|---|---|
| `get_reminder(token, message_id)` | read | Get the reminder set on a message; `remindAt` is null if there is none. |
| `set_reminder(token, message_id, timestamp)` | **write** | Set a reminder; `timestamp` is the Unix time (seconds) it fires. |
| `delete_reminder(token, message_id)` | **write** | Clear the reminder on a message. |

### Conversation management

| Tool | Kind | Description |
|---|---|---|
| `create_conversation(room_type, invite=None, room_name=None, source=None)` | **write** | Create a conversation. `room_type`: 1=one-to-one (set `invite`), 2=group, 3=public (set `room_name`). |
| `rename_conversation(token, name)` | **write** | Rename a conversation (max 255 chars). |
| `set_description(token, description)` | **write** | Set the conversation description (max 2000 chars). |
| `delete_conversation(token)` | **destructive** | Permanently delete a conversation and its history for ALL participants. Cannot be undone. |

### Participants

| Tool | Kind | Description |
|---|---|---|
| `list_participants(token)` | read | List participants — `attendeeId` (key for the tools below), `actorId`, `displayName`, `participantType`, `permissions`. |
| `add_participant(token, new_participant, source="users")` | **write** | Add a participant. `source`: users, groups, circles, emails, federated_users. |
| `remove_participant(token, attendee_id)` | **destructive** | Remove a participant's access. |
| `set_participant_permissions(token, attendee_id, mode="set", can_*=...)` | **write** | Set permissions via named boolean flags (`can_publish_audio`, `can_post_chat`, …). `mode`: set / add / remove. |

`token` always comes from `list_conversations()`. Conversation `type` codes: **1** = one-to-one, **2** = group, **3** = public, **4** = changelog, **6** = "Note to self".

> **Whether you are asked before a write or delete depends on your MCP client.** Read-only tools carry a `readOnlyHint: true` annotation; destructive ones (`delete_message`, `delete_conversation`, `remove_participant`) carry `destructiveHint: true`. Write tools carry neither, so a client can tell them apart from reads. The server cannot enforce a confirmation: the MCP specification only recommends that clients ask before sensitive operations, and treats annotations as hints. Check how your client handles tool approvals before you use it, and keep confirmations on, especially for deleting conversations, removing participants and changing permissions on shared or institutional channels.

## Installation

Requires **Python ≥ 3.10**. Both packages are on PyPI; installing the server pulls in the core automatically.

### uvx (no install)

```bash
uvx nextcloud-talk-mcp
```

### pipx

```bash
pipx install nextcloud-talk-mcp
```

### pip

```bash
pip install nextcloud-talk-mcp
```

### From source

```bash
git clone https://github.com/leiverkus/nextcloud-talk-mcp.git
cd nextcloud-talk-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -e packages/nextcloud-talk-core -e packages/nextcloud-talk-mcp
```

### Using the core directly

To embed the Talk client in your own Python project (no MCP), depend on just the core package:

```bash
pip install nextcloud-talk-core
```

```python
from nextcloud_talk_core import TalkClient

with TalkClient.from_env() as talk:  # reads NC_URL / NC_USER / NC_APP_PASSWORD
    for c in talk.list_conversations():
        print(c.token, c.name, c.unread)
```

## Configuration

The server reads three environment variables:

| Variable | Example | Notes |
|---|---|---|
| `NC_URL` | `https://cloud.example.com` | Base URL, **no** trailing slash. |
| `NC_USER` | `your-username` | Your Nextcloud username. |
| `NC_APP_PASSWORD` | `xxxxx-xxxxx-xxxxx-xxxxx` | An **app password**, not your login password. |

See [`.env.example`](.env.example) for a template. Missing or malformed variables produce a clear error at startup — not a traceback.

### Creating an app password

1. In Nextcloud, open **Settings → Security → Devices & sessions**.
2. Under **App passwords / App tokens**, enter a name (e.g. `talk-mcp`) and click **Create new app password**.
3. Copy the generated password immediately — it is shown only once.

**On SSO/SAML instances (e.g. universities), this is the only way to use the API.** The app password authenticates against Nextcloud directly, bypassing the identity provider and any two-factor prompt. Never use your actual login password.

## Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):

```json
{
  "mcpServers": {
    "nextcloud-talk": {
      "command": "uvx",
      "args": ["nextcloud-talk-mcp"],
      "env": {
        "NC_URL": "https://cloud.example.com",
        "NC_USER": "your-username",
        "NC_APP_PASSWORD": "xxxxx-xxxxx-xxxxx-xxxxx"
      }
    }
  }
}
```

If you installed from source into a virtualenv, point `command` at that interpreter instead:

```json
{
  "mcpServers": {
    "nextcloud-talk": {
      "command": "/absolute/path/to/nextcloud-talk-mcp/.venv/bin/python",
      "args": ["-m", "nextcloud_talk_mcp"],
      "env": {
        "NC_URL": "https://cloud.example.com",
        "NC_USER": "your-username",
        "NC_APP_PASSWORD": "xxxxx-xxxxx-xxxxx-xxxxx"
      }
    }
  }
}
```

Restart Claude Desktop; the tools then appear under the `nextcloud-talk` server.

## Security

- **Use an app password, never your login password.** App passwords are revocable per-device under Settings → Security and never expose your real credentials.
- **Keep secrets out of version control.** `.env` is gitignored; only `.env.example` (placeholders) is committed.
- **Confirmation depends on your MCP client.** Write tools (e.g. `send_message`) are not marked read-only, and destructive ones (`delete_message`, `delete_conversation`, `remove_participant`) carry `destructiveHint`. Whether the client asks before running them is up to the client and its settings; the server cannot enforce it. Keep tool approvals on.

## Contributing

Working on the server itself? See [AGENTS.md](AGENTS.md) for the conventions —
OCS envelope handling, per-domain API versions, write/destructive annotations,
the test fixture pattern, and the live-smoke discipline.

## License

[MIT](LICENSE) © Patrick Leiverkus
