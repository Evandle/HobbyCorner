# 🧩 Hobby Corner

A campus web app where students find people who share niche interests. Join or propose a **Hub** (for example "Pokemon Go" or "Uma Musume"), chat in it, plan meetups around campus, and stay safe with ratings, reports and blocking.

Built with Django as a CSIT327 project, organised as vertical slices: each feature is its own app.

## Features

| Area | What you can do |
|---|---|
| **Accounts** | Sign up with name, university email, username and password. Log in and out. |
| **Dashboard** | See your trust rating, interests, joined Hubs, chat activity from the last 24 hours, latest notifications and upcoming meetups. |
| **Profile** | Edit your name, email, bio, photo, campus area and up to 10 interests. |
| **Hubs** | Browse and search approved Hubs, join or leave them, and request new ones. Staff approve or reject requests. |
| **My Hubs / Suggested** | See your Hubs with who requested them, and discover Hubs that your fellow members belong to. |
| **Fresh Start chat** | Per-Hub chat with text and pictures. Messages are shown for 24 hours. New ones arrive by polling about every 4 seconds. You can delete your own. |
| **Discovery** | Plan meetups up to 14 days ahead, and answer "Interested" or "Going". You see meetups from your Hubs and at your campus area. |
| **Ratings and trust** | Rate people you share a Hub with, from 1 to 5. |
| **Safety** | View a member's page, report them or block them. Staff uphold or dismiss reports. |
| **Notifications** | Alerts for new ratings, report decisions and new meetups. |
| **Settings** | Save dark mode and email notification preferences (see [Known limitations](#known-limitations)). |

## Tech stack

- **Backend:** Python, Django 6.1
- **Database:** Supabase (PostgreSQL), with SQLite as the local fallback
- **Frontend:** Django templates, Bootstrap 5.3 (from a CDN), plain JavaScript
- **Libraries:** `psycopg`, `dj-database-url`, `python-dotenv`, `Pillow`

## Getting started

### Prerequisites

- Python 3.12 or newer (required by Django 6)
- Git
- Optional: a [Supabase](https://supabase.com) project. Without one, the app uses SQLite.

### Installation

```bash
git clone https://github.com/Evandle/HobbyCorner.git
cd HobbyCorner

python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

### Configuration

Create a `.env` file in the project root. Every value is optional for local development.

```env
# Supabase Postgres connection string. Leave unset to use SQLite.
# DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/postgres

# SECRET_KEY=replace-with-a-long-random-string
# DEBUG=True
# ALLOWED_HOSTS=localhost,127.0.0.1

# Comma-separated, subdomains included. Empty accepts any valid email.
# UNIVERSITY_EMAIL_DOMAINS=cit.edu
```

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | unset (SQLite) | Connects with SSL required. |
| `SECRET_KEY` | insecure development key | Set your own for any deployment. |
| `DEBUG` | `True` | Only the exact value `True` turns it on. |
| `ALLOWED_HOSTS` | empty | Required when `DEBUG` is off. |
| `UNIVERSITY_EMAIL_DOMAINS` | empty | Restricts which emails can be used. |

### Run it

```bash
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. The migrations also add eight starter campus areas (Library, Canteen, Gymnasium and others). Rename them to your real locations in the Django admin.

## Using the app

### Try it with two accounts

1. Register two users.
2. Log in as the first and request a Hub from **Hubs**.
3. Log in as a staff user and approve it under **Review**. The requester becomes its first member.
4. Log in as the second user and join the Hub.
5. Open the chat, plan a meetup under **Discover**, or open a member's page to rate them.

### Moderators

In the Django admin (`/admin/`), open **Users** and tick **Staff status**. Staff get the **Review** (Hub requests) and **Reports** buttons in the app. To manage records inside the admin itself, a user also needs permissions or superuser status.

Make approval and report decisions through the app's **Review** and **Reports** pages. Editing the status directly in the admin skips side effects: the requester is not added to an approved Hub, and no report notification is sent.

### Main routes

| URL | Page |
|---|---|
| `/` | Dashboard |
| `/register/`, `/login/` | Sign up and log in |
| `/profile/`, `/settings/` | Your profile and settings |
| `/hubs/` | Hub list |
| `/hubs/request/` | Request a new Hub |
| `/hubs/mine/`, `/hubs/suggested/` | My Hubs and suggestions |
| `/hubs/<id>/` | Hub details |
| `/chat/<hub_id>/` | Hub chat |
| `/discover/` | Meetups |
| `/people/<username>/` | A member's page |
| `/notifications/` | Notifications |
| `/hubs/review/` | Approve Hubs (staff) |
| `/moderation/reports/` | Review reports (staff) |

## How the rules work

- **Hub approval:** a requested Hub stays *pending* until staff decide. Until then only the requester and staff can see it.
- **Chat access:** only members of an approved Hub can read or post. Text is limited to 500 characters.
- **Pictures:** JPEG, PNG, GIF or WEBP, up to 2 MB.
- **Visibility:** you can open someone's page if you share an approved Hub with them and they have not blocked you.
- **Blocking:** hides the blocked person's chat messages and meetups from you, and stops them opening your page.
- **Meetups:** only Hub members can plan or RSVP. A meetup stays listed for 1 hour after it starts.
- **Trust rating:** calculated on demand, never stored.

```text
base   = average rating / 5 × 100     (100 if nobody has rated you)
rating = max(0, base − 10 × upheld reports)
```

## Maintenance

The chat hides messages older than 24 hours, but they stay in the database until you purge them:

```bash
python manage.py purge_expired_messages --dry-run   # preview
python manage.py purge_expired_messages             # delete messages and their pictures
```

Schedule it with Windows Task Scheduler or cron.

## Testing

```bash
python manage.py test               # everything
python manage.py test apps.chat     # one feature
```

`manage.py test` always uses a throwaway SQLite database, even when `DATABASE_URL` is set, so your Supabase data is not touched. This also means the PostgreSQL-only row-level security tests are skipped.

## Project structure

```text
HobbyCorner/
├── apps/
│   ├── login/, register/     # authentication
│   ├── home/                 # dashboard
│   ├── profile/              # profiles and interests
│   ├── user_settings/        # preferences
│   ├── hubs/                 # communities and approval
│   ├── chat/                 # 24-hour chat and purge command
│   ├── discovery/            # meetups and RSVPs
│   ├── locations/            # campus areas
│   ├── ratings/, safety/     # ratings, reports, blocks
│   ├── notifications/        # alerts, created through signals
│   ├── dbsecurity/           # Supabase row-level security
│   └── shared/               # picture validation, SQL preview
├── config/                   # settings and root URLs
├── templates/                # base.html and per-feature templates
├── static/                   # per-feature CSS, JS and images
├── docs/                     # JOIN and SUBQUERY notes
├── plans/                    # completed feature plans
└── manage.py
```

## Data model

```mermaid
erDiagram
    USER ||--o| PROFILE : has
    USER ||--o| USER_SETTINGS : has
    LOCATION |o--o{ PROFILE : "usual area"
    PROFILE ||--o{ PROFILE_INTEREST : lists
    INTEREST ||--o{ PROFILE_INTEREST : "listed in"
    USER ||--o{ HUB : requests
    USER ||--o{ HUB_MEMBERSHIP : joins
    HUB ||--o{ HUB_MEMBERSHIP : has
    HUB ||--o{ MESSAGE : contains
    USER ||--o{ MESSAGE : sends
    HUB ||--o{ MEETUP : hosts
    USER ||--o{ MEETUP : plans
    LOCATION ||--o{ MEETUP : "held at"
    MEETUP ||--o{ MEETUP_RSVP : receives
    USER ||--o{ MEETUP_RSVP : answers
    USER ||--o{ RATING : "gives and receives"
    USER ||--o{ REPORT : "files and receives"
    USER ||--o{ BLOCK : "makes and receives"
    USER ||--o{ NOTIFICATION : gets
```

## Database features

- **JOIN:** *My Hubs* uses `select_related` to fetch each Hub with the user who requested it.
- **SUBQUERY:** *Suggested Hubs* uses nested subqueries to find Hubs joined by people who share a Hub with you.

With `DEBUG` on, both pages show the generated SQL and print it to the terminal. See [docs/JOIN_SUBQUERY_NOTES.md](docs/JOIN_SUBQUERY_NOTES.md).

## Security notes

- After every `migrate` on PostgreSQL, the `dbsecurity` app enables **row-level security** on all tables in the `public` schema, with no policies. This blocks access through Supabase's public API roles, while Django, connecting as the table owner, keeps working. Set `ENABLE_RLS_ON_MIGRATE = False` in settings to turn this off.
- If other applications share the same Supabase database through its API, this will affect them.
- Never commit `.env`.

## Known limitations

- **Not production ready.** Set `SECRET_KEY`, `DEBUG=False` and `ALLOWED_HOSTS`, and add a production server plus static and media file hosting.
- Uploaded pictures are stored on local disk (`media/`) and served by Django only when `DEBUG` is on.
- The dark mode and email notification settings are saved, but not yet applied across the app. No notification emails are sent.
- University emails are checked by domain only; there is no verification email.
- Chat uses polling, not WebSockets. Deleted or expired messages disappear after a page reload.
- New chat messages do not create notifications.
- The app's time zone is `Asia/Manila`. Change `TIME_ZONE` in `config/settings.py` if needed.
