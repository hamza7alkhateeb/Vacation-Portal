# Demo accounts (local development only)

These users exist only in your local `backend/db.sqlite3`. Never use these passwords anywhere real.

Create or reset them (safe to re-run; refuses to run unless `DEBUG=True`):

```bash
docker compose exec backend python manage.py seed_demo
```

Log in at http://localhost:5173/login. **Password for every demo user: `Aya@123prod`**

| Username | Name | Role | Team | Use it to… |
|---|---|---|---|---|
| `eng.manager` | Sara Haddad | Manager | Engineering (manager) | Approve/reject Engineering requests |
| `eng.emp1` | Omar Khalil | Employee | Engineering | Create and submit requests |
| `eng.emp2` | Lina Nasser | Employee | Engineering | Second employee (overlap / privacy checks) |
| `sales.manager` | Karim Saleh | Manager | Sales (manager) | Shows a manager can't see/approve other teams |
| `sales.emp1` | Maya Aziz | Employee | Sales | Request from another team |
| `hr.admin` | Rana Odeh | HR Admin | – | Approve any request, incl. managers' (BR-04) |

The superuser `1002345678` (HR Admin, created with `createsuperuser`) is not part of the seed.

## Scenarios to try

1. **Happy path:** `eng.emp1` submits Annual leave → `eng.manager` approves → `eng.emp1`'s balance drops.
2. **Rejection needs a comment (BR-43):** `eng.manager` rejects without a comment → blocked.
3. **Manager's own request (BR-04):** `eng.manager` submits → they can't approve it; `hr.admin` can.
4. **Other team (§2):** `sales.manager` doesn't see Engineering requests at all.
5. **Own request (BR-03):** `hr.admin` submits → only `1002345678` (the other HR Admin) can decide it.
6. **Balance (BR-64):** request more than 14 Annual days in one year → submit is refused.
7. **Cancel approved leave (BR-45/52):** cancel before the start date → balance restored.
