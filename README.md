# Canvas CLI 🎓

A command-line tool that connects to the Canvas LMS REST API so you can check your upcoming assignments and current grades without ever opening a browser tab.

![Demo](assets/demo.gif)

---

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/canvas-cli.git
cd canvas-cli
```

### 2. Install Python dependencies

You need Python 3.8 or newer. Check with `python3 --version`.

```bash
pip3 install -r requirements.txt
```

> **No pip?** Install it with `python3 -m ensurepip --upgrade`, or follow the [pip install guide](https://pip.pypa.io/en/stable/installation/).

### 3. Create your Canvas API token

1. Log in to Canvas at [boisestatecanvas.instructure.com](https://boisestatecanvas.instructure.com).
2. Click your **profile picture** in the far-left sidebar → **Settings**.
3. Scroll to **Approved Integrations** → click **+ New Access Token**.
4. Set a Purpose (e.g., `CS4XX CLI Project`) and an expiry date, then click **Generate Token**.
5. **Copy the token immediately** — Canvas only shows it once!

### 4. Create your `.env` file

```bash
cp .env.example .env
```

Open `.env` and replace `your_canvas_token_here` with the token you just copied:

```
CANVAS_API_TOKEN=7~AbCdEfGhIjKlMnOpQrStUvWxYz...
CANVAS_BASE_URL=https://boisestatecanvas.instructure.com
```

### 5. Run the tool

```bash
python3 canvas_cli.py --help
```

---

## Usage Examples

### List all upcoming assignments (across every course)

```bash
python3 canvas_cli.py assignments
```

Expected output — a color-coded table sorted by due date:

```
╭─────────────────────────────────────────────────────────────────────────╮
│                     📚 Canvas Assignment Tracker                        │
╰─────────────────────────────────────────────────────────────────────────╯
                    Assignments (12 total)
╭──────────────────────┬──────────────────────┬──────────────────────┬─────────┬───────────╮
│ Due Date             │ Course               │ Assignment           │  Points │ Status    │
├──────────────────────┼──────────────────────┼──────────────────────┼─────────┼───────────┤
│ ⚠  TODAY  Fri Mar 14 │ CS 401 - Software... │ Lab 4 - REST APIs    │  25 pts │ Pending   │
│ Mon Mar 17  11:59 PM │ CS 305 - Systems...  │ Project Spec v2      │  50 pts │ Pending   │
│ Wed Mar 19  11:59 PM │ MATH 314 - Lin Alg   │ Homework 7           │  20 pts │ ✓ Graded  │
╰──────────────────────┴──────────────────────┴──────────────────────┴─────────┴───────────╯

Color key: Due today  Due in 1-2 days  Due this week  Later
```

### Filter assignments for a specific course

```bash
python3 canvas_cli.py assignments --course "CS 401"
```

### View current grades for all courses

```bash
python3 canvas_cli.py grades
```

Expected output:

```
╭──────────────────────────────────╮
│    📊 Canvas Grade Dashboard     │
╰──────────────────────────────────╯
        Current Grades
 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Course                    Grade    Score
 ─────────────────────────────────────────────
  CS 401 - Software Eng.      A      94.2%
  CS 305 - Systems Prog.      B+     87.5%
  MATH 314 - Linear Algebra   A-     91.0%
 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### List all active courses and their IDs

```bash
python3 canvas_cli.py courses
```

---

## API Endpoints Used

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/courses` | Retrieves all active course enrollments for the authenticated user. Used by every subcommand to build the course list. |
| `GET` | `/api/v1/courses/:id/assignments` | Returns all assignments for a given course, including due dates, point values, and submission status. Used by the `assignments` command. |
| `GET` | `/api/v1/courses/:id/enrollments` | Returns enrollment records including current/final letter grades and percentage scores. Used by the `grades` command. |

All three endpoints are paginated. The tool follows Canvas's `Link: rel="next"` headers automatically until all pages are exhausted.

---

## Reflection

**What I learned:** Before this project I had used APIs before, but always through a library that hid the HTTP layer entirely. Writing raw `requests.get()` calls and manually chasing pagination via `Link` headers showed me exactly what those abstractions do under the hood. Reading the Canvas API docs and matching the URL patterns to actual JSON responses also gave me a much better mental model of how REST APIs are designed — resources are nouns, HTTP verbs do the action, and IDs are just path segments.

**What was challenging:** The trickiest part was pagination. Canvas doesn't return a `total_pages` count; instead it embeds a `next` URL in the `Link` response header using RFC 5988 syntax. Parsing that header with a simple string split felt fragile, but it turned out to be exactly what the Canvas docs recommend. Another challenge was figuring out which enrollment record belonged to "me" — the `/enrollments` endpoint can return records for every student in the course if you're an instructor, so I had to pass `user_id=self` to scope it correctly.

**What I'd improve with more time:** I'd add a local SQLite cache so the tool doesn't have to re-fetch every course on each run — Canvas rate-limits heavy traffic, and with 6+ courses each spawning multiple paginated requests the startup time adds up. I'd also add a `calendar` command that exports all due dates to a `.ics` file for import into Google Calendar, since that's the feature I'd personally use every day. Finally, I'd package the tool with a proper `pyproject.toml` so it installs as a `canvas` command via `pip install -e .` rather than requiring `python3 canvas_cli.py`.
