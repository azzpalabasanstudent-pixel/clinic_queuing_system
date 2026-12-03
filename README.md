# Clinic Queuing and Management System

A web app for a small **Internal Medicine** clinic with **1 doctor and 1 assistant**, plus an online view for patients.
The clinic offers **one service: Consultation**. When getting a ticket, the patient writes what they want to have checked
(e.g. "high blood pressure", "cough for 3 days"), and the doctor sees it.
Built with **Python (Flask) + SQLite + HTML/CSS/JS**, with the queue written from scratch.
Everyone logs in, and each role (**Admin, Doctor, Patient**) only sees the pages it needs.

- **Information Management:** 3 related tables, full CRUD, JOIN reports, validation, parameterized SQL
- **Data Structures & Algorithms:** custom linked-list **Queue** + two-lane **Priority Queue** (Senior / PWD / Pregnant / Urgent first)

---

## 1. Setup (Windows / macOS / Linux)

Requires **Python 3.10+**.

```bash
# 1. go into the project folder
cd clinic_queuing_system

# 2. (optional) create a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux

# 3. install packages
pip install -r requirements.txt

# 4. create the database with sample data
python init_db.py

# 5. run the app
python app.py
```

Open **http://127.0.0.1:5000** and log in.

| Role | Username | Password | Lands on |
|---|---|---|---|
| Admin (assistant / nurse) | `admin` | `admin123` | Dashboard |
| Doctor | `doctor` | `doctor123` | Doctor's Panel |
| Patient account | `maria` | `patient123` | Get a Ticket (Maria is in today's queue) |
| Patient account | `juan` | `patient123` | Get a Ticket (family account: Juan, son Miguel, mother Lourdes) |

**Patient flow (3 steps):**
1. **Create account** on the Sign up page (the account holder can be the patient, a parent or a guardian).
2. **Register the patient** who will be consulted on *My Patients* — name, birth date, sex, contact, address and
   **Type of Patient** (Regular, PWD, Pregnant, Senior). The front desk checks the ID.
3. **Get a ticket** by choosing one of the registered patients and writing what they want to have checked.
   The Type of Patient decides the lane (priority or regular).
**Change these demo passwords before any real use.**
Open **http://127.0.0.1:5000/display** on a second monitor/TV for the "In Consultation" screen.

- Reset the data anytime: `python init_db.py`
- Empty database (no sample records): `python init_db.py --empty`
- Run all tests: `python -m pytest -v`

The seed file puts 4 patients in **today's** queue so the demo starts with a waiting line.

---

## 2. Project structure

```
clinic_queuing_system/
├── app.py              # Flask routes (web layer)
├── auth.py             # login, sign up, logout, role check (@login_required)
├── clinic_queue.py     # ★ DSA: Node, Queue, ClinicQueue (written from scratch)
├── db.py               # ★ IM: all SQL (parameterized), connection, transactions
├── validators.py       # input validation (incl. password rules) + helper functions
├── photos.py           # profile photo upload: checks, crops and resizes images (Pillow)
├── init_db.py          # creates / resets the database
├── database/
│   ├── schema.sql      # DDL: CREATE TABLE + constraints
│   └── seed.sql        # DML: sample records (fake data)
├── templates/          # HTML pages (Jinja2); _ui.html = icons, avatar, password fields
├── static/style.css    # design (teal theme, sidebar with icons, works on phones)
├── static/app.js       # password pop-up, show/hide password, live password checklist
├── uploads/avatars/    # profile photos (created automatically, not committed)
├── tests/
│   ├── test_queue.py   # DSA unit tests
│   └── test_app.py     # IM CRUD / validation / security tests
└── requirements.txt
```

**Architecture:** Browser (HTML form) → login/role check (`auth.py`) → Flask route (`app.py`) → validation (`validators.py`) →
`db.py` (sqlite3 driver, `?` placeholders) → SQLite database, and `clinic_queue.py` for the waiting line.

---

## 2b. Security and safety features

| Feature | How it works | Where |
|---|---|---|
| **Confirm with password before every change** | Every form that **updates or deletes** data (edit patient, delete patient, cancel ticket, delete record, account details, reset / deactivate / delete account) opens a pop-up: *"Confirm it's you"*. The password is checked again **on the server**, so the change is refused without it — even if someone skips the pop-up. | `static/app.js`, `app.password_confirmed()` |
| **Password rules with live checklist** | New passwords need **8+ characters, an uppercase letter, a lowercase letter and a number**. The checklist ticks each rule while typing, with a strength bar and a "passwords match" message. | `validators.PASSWORD_RULES`, `_ui.html → password_fields` |
| **Profile photo upload** | JPG / PNG / WEBP, max 2 MB. The file is opened with Pillow to make sure it is a real image, then cropped to a square, resized to 256×256 and saved with a random name. | `photos.py`, `/profile/photo` |
| **Passwords stored as hashes** | Never saved as plain text. | `werkzeug.security` |
| **Role-based pages** | Each role only opens its own pages. | `auth.login_required` |

Not every action asks for a password: **issuing a ticket, Call / Call Next and Done** are the clinic's normal flow and
must stay fast. **Creating** a new record and **changing your profile photo** don't ask either.

---

## 3. Pages by role

| Page | URL | Admin | Doctor | Patient | Main features |
|---|---|:-:|:-:|:-:|---|
| Login | `/login` | ✓ | ✓ | ✓ | Username + password, link to sign up, demo accounts |
| Sign up | `/signup` | | | ✓ | Step 1: create the online account (name, email, contact, username, password) |
| Dashboard | `/dashboard` | ✓ | | | Waiting / done / cancelled counts, In Consultation with **Mark as Done**, next in line with **Call** |
| Patients | `/patients` | ✓ edit | ✓ view only | | Add, search, edit, delete patients; click a name → Patient History |
| Patient History | `/patients/<id>` | ✓ | ✓ | | Patient info, visit summary, every visit (concern, status, times, fee, doctor's notes), date filter; Admin also gets Edit / Issue ticket |
| Queue | `/queue` | ✓ | | | Issue ticket, priority + regular lanes, Call Next, **Call** a specific patient, **Mark as Done / Done & Call Next**, Cancel |
| Doctor's Panel | `/doctor` | | ✓ | | Call Next, **Call** any waiting patient, patient in consultation (concern, past visits), optional notes, Done & Call Next |
| Visit Records | `/records` | ✓ | ✓ view only | | Filters + JOIN report + totals |
| User Accounts | `/users` | ✓ | | | Create staff accounts, activate/deactivate, reset password, delete |
| My Patients | `/me/patients` | | | ✓ | Step 2: register / edit / remove the patients under the account; shows each patient's lane |
| Get a Ticket | `/me` | | | ✓ | Step 3: choose a registered patient + write what to have checked; ticket cards with patients ahead, estimated wait, cancel |
| Visit History | `/me/visits` | | | ✓ | Visits and doctor's notes of the account's own patients only |
| My Account | `/profile` | ✓ | ✓ | ✓ | Upload photo; change full name, username, email, contact number; change password with rules checklist — every change asks for the password |
| In Consultation Display | `/display` | public | public | public | TV screen: big number, first name + initial, next 3 |

If a user opens a page that is not for their role, they are sent back to their own home page with
"You don't have access to that page." If they are not logged in, they are sent to the login page.

## 4. Database (Information Management)

### Relational schema
- **users**(<u>user_id</u>, username UNIQUE, password_hash, role, full_name, email UNIQUE, contact_no, photo, is_active, created_at)
- **patients**(<u>patient_id</u>, full_name, birth_date, sex, contact_no, address, patient_type, account_id → users (nullable), created_at), UNIQUE(full_name, birth_date)
- **visits**(<u>visit_id</u>, patient_id → patients, visit_date, ticket_no, priority_level, concern, fee, status, notes, time_in, time_served, time_done)

`patient_type` (Type of Patient) is one of **Regular, PWD, Pregnant, Senior**. Every visit is a Consultation;
`concern` holds what the patient wants checked and `fee` keeps the consultation fee at the time of the visit.

### Relationships
- **Patient 1 : M Visit** — a patient may have zero or many visits (partial); every visit must have one patient (total).
- **User 1 : M Patient** — one online account can register zero or many patients (e.g. a parent registers self, child and mother) (partial); a patient belongs to zero or one account — walk-ins registered by the front desk have no account (partial).

```mermaid
erDiagram
    PATIENTS ||--o{ VISITS : "has"
    USERS |o--o{ PATIENTS : "registers"
```

### Business rules and where they are enforced
| ID | Rule | Enforced in |
|---|---|---|
| BR-01 | A patient may have only one active (Waiting/In Consultation) ticket per day | `app.py → add_to_queue`, `db.has_active_ticket` |
| BR-02 | Senior, PWD, Pregnant and Urgent patients are served before Regular | `clinic_queue.ClinicQueue.call_next` |
| BR-03 | Status flow: Waiting → In Consultation → Done, or Waiting → Cancelled | `db.set_in_consultation / set_done / set_cancelled` (WHERE status = …) |
| BR-04 | Only one patient can be In Consultation at a time | `app.call_next_patient` |
| BR-05 | A patient with visits cannot be deleted | `FOREIGN KEY … ON DELETE RESTRICT` + app check |
| BR-06 | A patient cannot be registered twice (same full name + birth date); contact is 11 digits starting 09 and may be shared by family members | `UNIQUE (full_name, birth_date)`, `CHECK`, `validators.py` |
| BR-07 | Birth date cannot be in the future | `validators.validate_patient` |
| BR-08 | One service (Consultation); every ticket needs a written concern; fee ≥ 0 | `validators.validate_concern`, `CHECK (fee >= 0)` |
| BR-09 | Ticket numbers are unique per day (P-001, R-001…) | `UNIQUE (visit_date, ticket_no)` |
| BR-10 | Only cancelled tickets may be deleted from records | `db.delete_visit` |
| BR-11 | Each role can only open its own pages | `auth.login_required(...)` on every route |
| BR-12 | An account sees, edits and gets tickets only for its own patients | `db.get_account_patient(account_id, patient_id)` ownership check in every `/me` route |
| BR-13 | Usernames are unique; passwords ≥ 6 chars and stored as hashes | `UNIQUE`, `validators.validate_account`, `werkzeug.security` |
| BR-14 | Deactivated accounts cannot log in; admins cannot deactivate/delete themselves | `auth.login`, `app.toggle_user / delete_user` |
| BR-15 | A patient must be registered before a ticket can be issued | `/me/ticket` only accepts the account's registered patients |
| BR-16 | Type of Patient decides the lane (PWD, Pregnant, Senior → priority). Senior only for age 60+; a 60+ patient marked Regular becomes Senior; Pregnant only for female | `validators.validate_patient`, `CHECK` on `patients` |
| BR-18 | Every update or delete must be confirmed with the user's password | `app.password_confirmed()` on each update/delete route |
| BR-19 | New passwords: 8+ characters with uppercase, lowercase and a number | `validators.validate_password` |
| BR-17 | A walk-in record is linked (not duplicated) when the account registers the same name + birth date + contact | `app.my_save_patient` |

### Where the SQL is
| Operation | Function in `db.py` |
|---|---|
| INSERT | `add_patient`, `create_visit`, `create_user` |
| SELECT / search | `list_patients`, `get_patient`, `search_visits` |
| JOIN | `VISIT_JOIN` used by `search_visits`, `get_visit`, `patient_history`, `current_consultation`, `account_visits`; `list_patients` joins users; `list_users` uses `LEFT JOIN … GROUP BY` |
| UPDATE | `update_patient`, `link_patient`, `set_in_consultation`, `set_done`, `set_cancelled`, `update_account`, `set_photo`, `set_password`, `set_user_active` |
| DELETE | `delete_patient`, `delete_visit`, `delete_user` |
| Commit / rollback | `execute()` — commits on success, rolls back on any error |

---

## 5. Data structure (DSA)

**File:** `clinic_queue.py`

- `Node` — holds one ticket and a `next` link.
- `Queue` — singly linked list with `head` (front) and `tail` (back) pointers and a size counter.
- `ClinicQueue` — two `Queue` objects: `priority_lane` and `regular_lane`. `call_next()` always checks the priority lane first.

**Why a linked-list queue?** A Python list's `pop(0)` shifts every element → **O(n)**.
Our `dequeue()` just moves the `head` pointer → **O(1)**. `enqueue()` links at the `tail` → **O(1)**.

**Restart safety:** on startup, `load_queue_from_db()` reads today's `Waiting` visits (oldest first) and enqueues them again,
so the line order is never lost.

### Big-O table
| Feature | Method | Best | Average | Worst | Space |
|---|---|---|---|---|---|
| Issue ticket | `ClinicQueue.add()` → `enqueue()` | O(1) | O(1) | O(1) | O(n) |
| Call next patient | `ClinicQueue.call_next()` → `dequeue()` | O(1) | O(1) | O(1) | O(1) |
| Who is next? | `peek_next()` | O(1) | O(1) | O(1) | O(1) |
| Waiting count | `size()` | O(1) | O(1) | O(1) | O(1) |
| Cancel ticket | `cancel()` → `remove()` | O(1) (at head) | O(n) | O(n) | O(1) |
| Call a specific patient | `take()` → `remove()` | O(1) (at head) | O(n) | O(n) | O(1) |
| Patient's place in line | `position(visit_id)` | O(1) (first) | O(n) | O(n) | O(1) |
| Show lanes / next 5 | `to_list()`, `upcoming(k)` | O(k) | O(n) | O(n) | O(n) |

### Where the DSA runs in the UI (say this during the demo)
- **Issue Ticket** → `clinic_queue.add()` → `enqueue()`
- **Call Next** → `clinic_queue.call_next()` → `dequeue()` from the priority lane first
- **"Next to be called"** → `peek_next()`
- **Cancel** → `remove()` walks the linked list
- **Patient's "Patients ahead of you"** → `position()` walks the priority lane first, then the regular lane
- **Call Next on an empty queue** → `QueueEmptyError` → message "No patients waiting." (no crash)

### Possible live-code challenges (practice these)
- Show queue size in the console: add `print(clinic_queue.waiting_count())` inside `call_next_patient()`.
- Serve regular first: swap the two `if` blocks in `ClinicQueue.call_next()`.
- Add a new priority type: add it to `PRIORITY_TYPES`, the schema CHECK, and `PRIORITY_LEVELS`.

---

## 6. Test cases (`python -m pytest -v`)

| ID | Feature | Input / scenario | Expected result |
|---|---|---|---|
| A01 | Login | Correct username/password for each role | Goes to that role's home page |
| A02 | Login | Wrong password | "Wrong username or password" |
| A03 | Access | Open /patients without logging in | Sent to login page |
| A04 | Access | Patient opens admin/doctor pages | Blocked, sent to own dashboard |
| A05 | Access | Doctor tries to add a patient / open Queue or Users | Blocked; viewing patients still allowed |
| A06 | Sign up | Create account | Account only, sent to My Patients |
| A07 | Rule | New account with no patients tries to get a ticket | "Register a patient" shown; ticket refused |
| A08 | Sign up | Short password, mismatched confirm, taken username | Error messages |
| A09 | Patient | Register a child, then get a ticket for her | Ticket issued to the child |
| A10 | Patient | Visit History | Only the account's own patients |
| A11 | Admin | Deactivate account, then log in | "This account is deactivated" |
| A12 | Profile | Change password, log in with new one | Works |
| T01 | CREATE | Valid new patient | Saved with new ID |
| T02 | CREATE | Missing full name | Error, nothing inserted |
| T03 | CREATE | Same name + birth date as an existing patient | "already registered" |
| T04 | CREATE | Contact "12345", birth date 2999 | Both errors shown |
| T05 | READ | Search "Maria"; records JOIN | Correct rows with doctor's notes |
| T06 | UPDATE | Change address of patient 1 | New value saved |
| T07 | UPDATE | Nonexistent ID 9999 | "Patient not found" |
| T08 | DELETE | Patient with visits | Blocked, record kept |
| T09 | DELETE | Patient without visits | Deleted |
| T10 | DSA | Call next with R-001 older than P-001 | P-001 called first |
| T11 | Rule | Second ticket same day | "already has an active ticket" |
| T12 | DSA | Serve everyone, then Call Next | "No patients waiting", no crash |
| T13 | Rule | Call Next while someone is In Consultation | "Mark it as Done first" |
| T14 | DSA | Cancel waiting ticket | Removed from queue, status Cancelled |
| T15 | Rule | Get a ticket with an empty concern | "write what the patient wants to have checked" |
| T16 | Patient | Account cancels its own ticket | Status Cancelled |
| P01 | Priority | Register patient born 1950 as "Regular" | Saved as Senior → priority lane (P-ticket) |
| P02 | Priority | Choose Senior for a 31-year-old | Error "aged 60 and above" |
| P03 | Priority | Pregnant + Male | Error "only for female patients" |
| P04 | Priority | PWD patient gets a ticket | Priority lane |
| P05 | Family | 3 family members (shared contact) get tickets | 3 tickets; the mother is Senior |
| P06 | Security | Get / cancel / edit another account's patient | Refused; data untouched |
| P07 | Link | Register an existing walk-in (same name, birth date, contact) | Record linked, no duplicate |
| P08 | Link | Register a patient already under another account | Refused with message |
| N01 | Type | Admin registers a 68-year-old as Senior, issues ticket | P-ticket, concern + ₱500 fee saved |
| N02 | History | Admin and Doctor open /patients/1 | Patient info and all visits shown |
| N03 | History | Date filter on history | Only visits in range |
| N04 | Security | History "back" link pointing to another site | Ignored |
| N05 | History | Patient ID that doesn't exist | "Patient not found" |
| N06 | Account | Change name, username, email, contact | Saved |
| N07 | Account | Bad email / contact, taken username | Error messages |
| N08 | Account | Doctor edits own name | Saved |
| N09 | Sign up | Missing email and contact | Error messages |
| N10 | Removed | Open /services | "Page not found" |
| V01 | Verify | Edit a patient without the password | "Verification failed", nothing changed |
| V02 | Verify | Change account details with a wrong password | Refused |
| V03 | Verify | Delete patient / cancel ticket without the password | Refused |
| V04 | Verify | Account edits own patient without, then with, the password | Refused, then saved |
| V05 | Verify | Register a NEW patient | No password needed (nothing existing changes) |
| W01 | Password | "short", no uppercase, no number, mismatch | Each rule reported |
| W02 | Password | Sign-up page | Checklist "Password must contain…" shown |
| U01 | Photo | Upload a PNG | Saved as a 256×256 JPG |
| U02 | Photo | Fake image, .exe file, no password | All refused |
| U03 | Photo | Remove photo | Photo cleared |
| U04 | Security | `/photo/../app.py` | Source file never served |
| C01 | Call | Doctor presses **Call** on R-002 | R-002 in consultation, removed from the queue |
| C02 | Call | Call while someone is in consultation | "Mark it as Done first" |
| C03 | Done | Doctor: Done & Call Next with no notes | Done, next patient called |
| C04 | Done | Admin: Mark as Done / Done & Call Next | Works from Queue and Dashboard |
| C05 | Access | Patient account tries to call a patient | Refused |
| R01 | Wording | Doctor's panel and TV screen | "In Consultation", never "Now Serving" |
| Q01–Q09 | DSA unit | FIFO order, empty dequeue, peek, remove head/middle/tail, priority order, position, empty call | All pass |

## 7. Demo script (matches both subjects' required sequence)
1. Run `python app.py`, open the login page. Log in as **admin** → Dashboard (data from SQLite).
2. Visit Records → show the JOIN table.
3. Patients → add a valid patient → it appears in the list (and in DB Browser for SQLite).
4. Try a duplicate contact number → error message.
5. Edit a patient → the **"Confirm it's you"** pop-up asks for your password → updated value shown.
   Try a wrong password → "Verification failed", nothing changed.
6. Try to delete Juan Dela Cruz → blocked (has visits). Delete the new patient → works.
7. Queue → issue tickets to one Regular and one Senior → Senior goes to the priority lane.
8. Open the TV display (`/display`) in another window.
9. Log out → **Create an account** → you must **register a patient** first → register a patient born before 1966
   → it becomes **Senior** automatically → Get a Ticket → it goes to the priority lane (P-ticket).
   Show the error when choosing Pregnant for a male patient.
10. Try to open `/users` as juan → "You don't have access to that page."
11. Log out → log in as **doctor** → Call Next → the priority patient is called first; the **In Consultation** screen updates.
12. Write notes → Done & Call Next. Keep going until "No patients waiting" (edge case).
13. My Account → upload a photo (pop-up asks for the password) → type a new password and show the checklist ticking.
14. Open `clinic_queue.py` (enqueue/dequeue/position), `db.py` (a `?` parameterized query) and `auth.py` (role check) and explain.

## 8. Notes
- All names and contact numbers in `seed.sql` are fake.
- Passwords are stored as salted hashes (`werkzeug.security`), never as plain text.
- Logout uses a POST button so a link cannot log someone out by accident.
- `SECRET_KEY` can be set as an environment variable; the default is for local use only.
- To view the database directly, open `clinic.db` with **DB Browser for SQLite** (free).
# clinic_queuing_system
