# Housekeeping board

A small housekeeping product for a hotel: a phone-first board of rooms, an API that stores rooms and tasks, and an AI feature that turns guest messages into work for staff.

**Live:** `https://YOUR-APP.onrender.com` &nbsp;·&nbsp; **API docs:** `https://YOUR-APP.onrender.com/docs`

> The free hosting sleeps after 15 minutes without visitors. The first visit after that takes about a minute, and the demo starts again from its 10 starting rooms.

## What it does

- **Board.** Rooms grouped as occupied, dirty and ready. Rooms with a guest arriving today come first.
- **Room sheet.** Tap a room to check the guest out, assign a cleaner, mark it cleaned or check a guest in. Each takes one tap.
- **Room rules.** Checking out makes the room dirty and creates a cleaning task. Completing that task makes it ready.
- **Guest requests.** Type a message such as "Can I have extra towels, and please skip cleaning today." A configured LLM interprets every message. Unclear requests and model failures go to staff review. Without a model key, the offline demo recognizes common towel, dinner menu and skip-cleaning requests locally.
- **Review list.** Anything unclear, or anything the AI fails on, appears at the top of the board for a person to handle. Nothing is lost and nothing is made up.
- **Booking updates.** `POST /api/booking-events` accepts updates that arrive twice or out of order, and the rooms still end up correct.

## How it's built

| | |
|---|---|
| Back end | Python, FastAPI, SQLModel, SQLite |
| Front end | Vue 3 with Vite, no UI library |
| AI | Groq, `openai/gpt-oss-20b`, strict JSON schema output, through the OpenAI-compatible client |
| Hosting | One Docker container on Render: FastAPI serves both the API and the built Vue app |

```
backend/app/
  models.py          database tables: Room, Task, Note, GuestRequest, BookingEvent
  services.py        room lifecycle and booking updates (all the rules live here)
  guest_requests.py  message -> AI -> checks -> tasks/notes, or review
  ai.py              the LLM call and the shape of its answer
  api.py             HTTP routes, kept thin
frontend/src/
  App.vue            the board
  components/        RoomCard, RoomSheet, GuestRequestSheet, ReviewQueue, BottomSheet
```

## Decisions

**Simple data model.** A room has a status. Work is a `Task`, either the cleaning task created at checkout or a guest request. A `Note` is something staff need to know but not do, such as "skip cleaning today". Notes are cleared when the guest checks out, because they belong to that stay.

**Rules in one place.** Every state change goes through `services.py`. Actions that make no sense return `409` with a reason, for example "Room 104 is ready. Only occupied rooms can be checked out." The board shows these messages as they are.

**The AI only suggests.** The guest's message is saved before the LLM is called, so it can't be lost. The LLM must answer in a strict JSON schema, and the answer is validated again. It goes on the board only if:
- the AI wasn't unsure, and found something to do
- the room was chosen by staff, or it appears word for word in the message (so a room can't be made up)
- the room exists and has a guest in it

Otherwise it goes to the review list with a plain reason. The AI can only add tasks and notes. It can never change a room's status, so a strange message can't check anyone out.

**Messy updates.** Each update's `event_id` is stored, so a repeat is ignored. Each room remembers when its latest change happened (`last_change_at`), so an update that happened earlier than that is ignored as stale. Staff actions count as changes too. That way a late checkout from the booking system can't undo a check-in that staff did afterwards.

**Restraint.** No login (the brief says anyone with the link), no websockets (the board refreshes every 15 seconds and after each action), and a fixed list of four cleaners.

## Trade-offs and what I'd do next

- SQLite on free hosting resets when the service sleeps. For real use I'd set `DATABASE_URL` to a hosted Postgres database.
- The cleaner list is hard-coded. Next I'd add a staff table and let each cleaner see only their rooms.
- "Arriving today" comes from the seed data. A real version would get arrivals from the booking system.
- I'd add a small set of real guest messages as an AI evaluation, to measure whether prompt changes improve the results.

## Run it locally

```bash
# Back end (Python 3.12+)
cd backend
pip install -r requirements-dev.txt
# For live AI, save LLM_API_KEY=your_groq_key in backend/.env.
uvicorn app.main:app --reload --env-file .env  # http://localhost:8000/docs
# For the offline demo, omit --env-file .env.

# Front end, in another terminal (Node 20+)
cd frontend
npm install
npm run dev                         # http://localhost:5173
```

Run the tests with `cd backend && pytest`.

| Setting | Default | |
|---|---|---|
| `LLM_API_KEY` | none | Groq API key. Keep it out of the repo. |
| `LLM_MODEL` | `openai/gpt-oss-20b` | |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | Any OpenAI-compatible provider works |
| `HOTEL_TIMEZONE` | `Asia/Kolkata` | Decides what "today" means |
| `DATABASE_URL` | `sqlite:///./housekeeping.db` | |

## Try the booking updates

Open `/docs`, find `POST /api/booking-events` and send the sample from the brief as a list:

```json
[
  {"event_id": "e1", "type": "checkout", "room": "101", "occurred_at": "2027-01-10T10:00:00Z"},
  {"event_id": "e1", "type": "checkout", "room": "101", "occurred_at": "2027-01-10T10:00:00Z"},
  {"event_id": "e2", "type": "checkin", "room": "102", "occurred_at": "2027-01-10T14:00:00Z"},
  {"event_id": "e3", "type": "checkout", "room": "102", "occurred_at": "2027-01-10T09:00:00Z"}
]
```

The response reports `applied`, `duplicate`, `applied`, `stale`. Room 101 is then dirty with one cleaning task, and room 102 is still occupied. `POST /api/demo/reset` puts the rooms back to their starting state.

## API

| Method | Path | |
|---|---|---|
| GET | `/api/rooms` | All rooms, with open tasks and notes |
| GET | `/api/rooms/{number}` | One room |
| POST | `/api/rooms/{number}/check-out` | Occupied to dirty, and creates a cleaning task |
| POST | `/api/rooms/{number}/check-in` | Ready to occupied |
| GET | `/api/cleaners` | Names you can assign |
| PATCH | `/api/tasks/{id}` | Assign a cleaner: `{"assignee": "Asha"}` |
| POST | `/api/tasks/{id}/complete` | A completed cleaning task makes the room ready |
| DELETE | `/api/notes/{id}` | Dismiss a note |
| GET | `/api/guest-requests?status=needs_review` | The review list |
| POST | `/api/guest-requests` | `{"message": "...", "room_number": null}` |
| POST | `/api/guest-requests/{id}/resolve` | `{"action": "task" or "note" or "dismiss", "room_number", "text"}` |
| POST | `/api/booking-events` | One update or a list |
| POST | `/api/demo/reset` | Back to the starting rooms |
