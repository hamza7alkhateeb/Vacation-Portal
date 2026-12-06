# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Vacation (leave) request portal, MVP stage. The skeleton is in place; leave features are not built yet.

**Stack:** Django 5.2 + Django REST Framework + SQLite (`backend/`), React 19 + react-router-dom + Bootstrap 5 (`frontend/`). Vite is only the dev server/bundler. The app code is plain React JS (`.jsx`, no TypeScript). Tests use pytest + pytest-django. Frontend lint is oxlint.

```
docker-compose.yml     backend (host port 8002 → container 8000) + frontend (port 5173)
docs/leave-policy.md   business rules — source of truth
backend/
  config/              Django project (settings, urls)
  accounts/            custom User model (role: EMPLOYEE / MANAGER / HR_ADMIN)
  leaves/              leave requests, types, balances, holidays
frontend/
  src/main.jsx         entry: BrowserRouter + Bootstrap CSS imported here
  src/App.jsx          routes/components
```

## Everything runs in Docker

There is no local venv and no local Node. Every command goes through `docker compose`:

```bash
docker compose up -d                       # start backend + frontend
docker compose logs -f backend             # follow logs

# Backend one-off commands
docker compose run --rm --user "$(id -u):$(id -g)" backend python manage.py makemigrations
docker compose run --rm --user "$(id -u):$(id -g)" backend python manage.py migrate
docker compose run --rm backend python manage.py shell
docker compose run --rm backend python manage.py createsuperuser
docker compose run --rm backend pytest                                   # all tests
docker compose run --rm backend pytest leaves/tests.py                   # one file
docker compose run --rm backend pytest leaves/tests.py::test_name        # one test
docker compose run --rm backend pytest -k "BR_23"                        # by rule ID in test name

# Frontend (with the stack up)
docker compose exec frontend npm run lint
docker compose exec frontend npm run build
```

- **Pass `--user "$(id -u):$(id -g)"` on any command that writes files** (makemigrations, startapp, adding npm packages). Without it the files are created as root on the host.
- **Adding an npm package:** run
  `docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/frontend:/app" -w /app node:22-alpine npm install --package-lock-only <pkg>`
  and then `docker compose restart frontend`. The container's `npm install` on start picks up the new package. `node_modules` lives in an anonymous container volume, not on the host. That is also why `docker compose run --rm frontend ...` starts with an empty `node_modules`, so use `exec` against the running service instead.
- **Adding a Python package:** add it to `backend/requirements.txt`, then `docker compose build backend`.
- `AUTH_USER_MODEL = "accounts.User"`. Always reference users via `settings.AUTH_USER_MODEL` / `get_user_model()`, never `django.contrib.auth.models.User`.
- CORS allows only `http://localhost:5173` (`CORS_ALLOWED_ORIGINS` in `config/settings.py`). `CorsMiddleware` must stay first in `MIDDLEWARE`.

## Source of truth: `docs/leave-policy.md`

- If code and `docs/leave-policy.md` disagree, **the doc wins**. Fix the code, or raise the conflict. Don't silently diverge.
- Every rule has an ID (`BR-01` … `BR-92`). Reference the relevant IDs in code comments (e.g. `# BR-12: no medical note required`) and in test names (`test_BR_23_weekend_only_range_rejected`), so rules trace to code and QA cases.
- §12 lists what is out of scope for the MVP (SSO, carry-over, notifications, delegation, attachments, mobile, payroll). Don't build these unless asked.
- New leave types are added with the `/add-leave-type` skill (BR-11).

## Rules that shape the architecture

- **Permissions are always checked on the server (BR-05).** Every permission in the §2 matrix is enforced in DRF permission classes / queryset scoping. Hiding a button in React is never the enforcement. A user can never approve/reject their own request (BR-03). A Manager's own requests go to an HR Admin (BR-04).
- **State machine (§6, BR-40/41):** model request status as an explicit transition table. Any transition not listed is refused server-side. Rejected and Cancelled are terminal. Every transition records actor, timestamp and comment (BR-44). Rejection requires a comment (BR-43).
- **Validation runs twice (§8):** the same checks run on submit *and* on approve. Share one validation routine. A failure at approval leaves the request Pending (BR-65).
- **Working days (§4):** weekend days (Friday + Saturday) come from configuration, not hard-coded (BR-21). Public holidays are excluded. Half-days count 0.5, are single-day only, and can't fall on weekends/holidays (§5). The §4 examples table is a ready-made test fixture.
- **Balances are per user × leave type × calendar year (BR-10).** Deduct on approval, restore in full when an approved request is cancelled. A request spanning two years deducts/restores each day against the year it falls in, and the sufficiency check is per year (BR-56, BR-64). Unpaid has no balance.
- **Overlap (BR-63):** only Pending and Approved requests count. A half-day occupies the whole date (BR-33).
- **Dates are plain calendar dates** (`DateField`, `YYYY-MM-DD`), with no time or time zone (BR-70). Use `date.today()` / `timezone.localdate()` for "today" comparisons (BR-45, BR-66), never datetimes.
- **Team calendar privacy (BR-92):** the API returns only Approved leave and must not expose the leave reason to other employees. The leave type is shown, except private types (Sick) appear as "Leave" to anyone but the employee, their Manager and HR. Strip/mask in the serializer, not the UI.
