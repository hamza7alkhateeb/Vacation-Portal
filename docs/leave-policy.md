# Leave Policy – Business Rules

> **Status:** Final for MVP
> **Owner:** Dev team
> This file is the single source of truth for development and QA. If the code and this file disagree, this file wins. Rule IDs (e.g. `BR-12`) are referenced in code comments, tests and QA cases.

---

## 1. Roles

| Role | Description |
|---|---|
| **Employee** | Requests and manages their own leave. |
| **Manager** | An employee who also approves leave for their direct team. |
| **HR Admin** | Manages holidays and balances and can approve any request. |

- **BR-01** Every user has exactly one role.
- **BR-02** Every Employee and Manager belongs to one team. Each team has one Manager.
- **BR-03** A user can never approve or reject their own request, whatever their role.
- **BR-04** A Manager's own requests are approved by an HR Admin.
- **BR-05** Every permission is enforced on the server. Hiding a button in the UI is not enough.

## 2. Permissions

| Action | Employee | Manager | HR Admin |
|---|---|---|---|
| View own balance and requests | Yes | Yes | Yes |
| Create, submit or cancel own request | Yes | Yes | Yes |
| View team requests | No | Own team | All |
| Approve or reject requests | No | Own team only | All |
| Approve own request | No | No | No |
| View team calendar | Own team | Own team | All |
| Manage public holidays | No | No | Yes |
| Adjust balances | No | No | Yes |

## 3. Leave types

| Type | Annual allowance | Balance limit | Past dates allowed |
|---|---|---|---|
| **Annual** | 14 days | Cannot exceed remaining balance | No |
| **Sick** | 14 days | Cannot exceed remaining balance | Yes |
| **Unpaid** | – | No limit | No |

- **BR-10** Balances are tracked per user, per leave type, per calendar year.
- **BR-11** New leave types are added through `/add-leave-type` (migration, seed data, UI option and tests).
- **BR-12** Sick leave does not require a medical note or any attachment.

## 4. Working days

- **BR-20** Only working days count toward a request's length.
- **BR-21** Weekend days are **Friday and Saturday**. They are stored as configuration, not hard-coded.
- **BR-22** Public holidays maintained by HR Admin are excluded.
- **BR-23** A request whose range contains no working days (e.g. only a weekend) is rejected at submission.
- **BR-24** Request length = number of working days between start and end date, inclusive.

**Examples:**

| Range | Contains | Working days |
|---|---|---|
| Sun → Thu | 5 weekdays | 5 |
| Thu → Sun | Thu, Fri, Sat, Sun | 2 |
| Sun → Thu, with a holiday on Tue | 4 weekdays + 1 holiday | 4 |
| Fri → Sat | Weekend only | Invalid (BR-23) |

## 5. Half days

- **BR-30** A half-day counts as **0.5 days**.
- **BR-31** A half-day is only allowed on a single-day request (start date = end date).
- **BR-32** A half-day cannot fall on a weekend or public holiday.
- **BR-33** For overlap checks, a half-day occupies the whole date. Two half-days on the same date are not allowed in the MVP.

## 6. Request lifecycle

```
Draft ──► Pending ──► Approved ──► Cancelled
              │
              ├──► Rejected
              └──► Cancelled
```

| From | To | Who | Notes |
|---|---|---|---|
| Draft | Pending | Owner | All validations in §8 run. |
| Pending | Approved | Manager of owner's team, or HR Admin | Validations re-run; balance deducted. |
| Pending | Rejected | Manager of owner's team, or HR Admin | **Comment required.** |
| Pending | Cancelled | Owner | Any time. No balance change. |
| Approved | Cancelled | Owner | **Only before the start date.** Balance restored. |

- **BR-40** **Rejected** and **Cancelled** are final. No transitions out of them.
- **BR-41** Any transition not in the table above is refused by the server.
- **BR-42** A Draft can be edited or deleted by its owner. Pending and later requests cannot be edited; the owner cancels and creates a new one.
- **BR-43** An approval comment is optional; a rejection comment is required.
- **BR-44** Every state change records who made it, when, and the comment (if any).
- **BR-45** An Approved request can only be cancelled while today is **before its start date**. Once the leave has started or ended, it cannot be cancelled.

## 7. Balance

- **BR-50** Remaining balance = annual allowance + HR adjustments − approved days.
- **BR-51** Balance is deducted **on approval**, not on submission.
- **BR-52** Balance is restored **in full** when an approved request is cancelled.
- **BR-53** Cancelling a Pending request does not change the balance.
- **BR-54** HR Admin can adjust a balance up or down. Each adjustment needs a reason and is logged.
- **BR-55** A balance can never go below zero (except Unpaid, which has no balance).
- **BR-56** A request that spans two calendar years deducts each working day from the balance **of the year it falls in**. On cancellation, each year's balance is restored by the same amounts.

## 8. Validation on submit and approve

These checks run on **submit** and again on **approve**, because the balance or other requests may have changed in between. The one exception is BR-66 (past dates), which is checked on **submit only**.

- **BR-60** Start date must be on or before end date.
- **BR-61** Leave type must exist.
- **BR-62** Reason is optional.
- **BR-63** **No overlap:** the date range must not overlap any of the owner's other **active** requests. Active means **Pending or Approved**. Drafts, Rejected and Cancelled requests do not count.
- **BR-64** **Sufficient balance:** requested working days must not exceed the remaining balance for that leave type. Unpaid is exempt. For a request spanning two years, the check is done **per year** (BR-56).
- **BR-65** If a check fails at approval time, the approval is refused with a clear error; the request stays Pending.
- **BR-66** **Past dates:** the start date must be today or later, **except for Sick leave**, which may be requested for past dates. Checked **on submit only**: a request submitted in time can still be approved after its start date, so a late approval never penalises the employee.

## 9. Dates

- **BR-70** Dates are stored as calendar dates only (`YYYY-MM-DD`), with **no time and no time zone**.
- **BR-71** A request may span two calendar years (see BR-56 and BR-64).

## 10. Public holidays

- **BR-80** Only HR Admin can add public holidays.
- **BR-81** Public holidays are set in advance and are not changed afterwards. Approved requests are never recalculated.

## 11. Team calendar

- **BR-90** Shows **Approved** leave only.
- **BR-91** Employees and Managers see their own team; HR Admin sees everyone.
- **BR-92** Shows who is off, the leave dates and the leave type. The leave **reason is not shown** to other employees (privacy). **Sick** leave is shown as **"Leave"** to other employees; only the employee, their team's Manager and HR Admins see that it is Sick leave.

## 12. Out of scope (MVP)

SSO · carry-over rules · email or Slack notifications · delegation when a manager is away · attachments (including medical notes) · mobile app · payroll integration.