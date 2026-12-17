# Chat Messenger (React Native + Django + PostgreSQL)

A mobile chat app: one-to-one and group chats, live delivery over WebSockets,
typing indicators, unread counts and full-text message search.

I designed and first built this app in November 2020, working across the
mobile app, the backend and the PostgreSQL database.

_Rebuilt in 2026 with AI-assisted coding from my original November 2020 project (original code lost)._

```
mobile/    React Native (Expo) app: log in, chat list, chat screen
backend/   Django REST API + Django Channels WebSockets, PostgreSQL
```

## Features

- Sign up and log in with token authentication
- Direct chats (one per pair of people) and named group chats
- Messages pushed live to everyone in the chat over a WebSocket
- "Typing…" indicator
- Unread count per chat and a read marker that only moves forward
- Message history loaded page by page as you scroll up
- Full-text search across your own chats, with highlighted matches

## How PostgreSQL is used

The database does more than store rows here. These are the parts worth reading:

**One direct chat per pair of people.** A direct chat stores a key such as
`"4:9"` (the two user ids, smallest first). A partial unique index makes the
database refuse a second direct chat for the same pair, even if both people tap
"start chat" at the same moment:

```sql
CREATE UNIQUE INDEX one_direct_chat_per_pair ON chat_conversation (direct_key) WHERE kind = 'direct';
```

**Full-text search** with a GIN expression index, so search doesn't scan every
message. `websearch_to_tsquery` accepts what people naturally type (quotes,
`or`, `-word`), stemming makes "meet" find "meeting", and `ts_headline`
returns the matching words highlighted:

```sql
CREATE INDEX msg_body_search ON chat_message USING gin (to_tsvector('english', body));
```

**Chat list in one query.** Each chat's last message and the unread count come
from correlated subqueries in a single SQL statement, not one query per chat
(`chat/services.py: conversations_for`).

**Keyset pagination for history.** Older messages load with
`WHERE id < :before ORDER BY id DESC LIMIT 31`, backed by an index on
`(conversation_id, id DESC)`. Unlike `OFFSET`, it stays fast deep into a long
chat and doesn't skip or repeat messages when new ones arrive.

**Portability note.** `tsvector`, `ts_headline` and partial unique indexes are
PostgreSQL features. Other databases need their own equivalents: a different
full-text engine, and a function-based unique index or a separate pairs table
for the one-chat-per-pair rule.

## Run the backend

With Docker (PostgreSQL + Redis + API on port 8000):

```bash
docker compose up --build
```

Without Docker (needs PostgreSQL running locally):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
createdb chat
python manage.py migrate
daphne -p 8000 config.asgi:application
```

Without `REDIS_URL`, WebSocket events use an in-memory channel layer, which is
fine for a single process. Set `REDIS_URL` when running more than one.

## Run the mobile app

```bash
cd mobile
npm install
npx expo start
```

Set the backend address in `mobile/app.json` (`expo.extra.apiUrl`). On a real
phone, use your computer's LAN address, for example `http://192.168.1.20:8000`.

## API

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/auth/register/` | `{"username", "password"}` → `{"token"}` |
| POST | `/api/auth/token/` | Log in → `{"token"}` |
| GET | `/api/conversations/` | Your chats with last message and unread count |
| POST | `/api/conversations/direct/` | `{"username"}`: open or create a direct chat |
| POST | `/api/conversations/group/` | `{"title", "members": [...]}` |
| GET | `/api/conversations/<id>/messages/?before=<id>` | 30 messages per page |
| POST | `/api/conversations/<id>/messages/` | `{"body"}` |
| POST | `/api/conversations/<id>/read/` | `{"message_id"}` |
| GET | `/api/search/?q=...` | Full-text search in your chats |
| WS | `/ws/conversations/<id>/?token=...` | Live `message`, `read` and `typing` events |

Send `Authorization: Token <token>` with every HTTP request.

## Tests

```bash
cd backend && python manage.py test
```

19 tests run against a real PostgreSQL database: auth, direct and group chats,
the one-chat-per-pair constraint, paging, unread counts, read markers, search,
and the WebSocket events (live delivery, typing, rejecting non-members).

## Licence

MIT
