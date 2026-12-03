"""
app.py  -  WEB LAYER (Flask)

Flow:  Browser (HTML form)  ->  Flask route (role check in auth.py)
       ->  validators.py  ->  db.py (SQLite, parameterized SQL)
       +   clinic_queue.py (custom Queue)

Run:   python app.py      then open http://127.0.0.1:5000
"""
import os
import sqlite3
from datetime import datetime

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template, session, url_for, request, send_from_directory,
                   url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import db
from auth import login_required, register_auth_routes
from clinic_queue import ClinicQueue, QueueEmptyError
from validators import (PRIORITY_LEVELS, SELECTABLE_TYPES, SENIOR_AGE, SEX_OPTIONS, STAFF_ROLES, STATUSES,
                        PASSWORD_RULES, compute_age, priority_preview, short_name, validate_account_details,
                        validate_concern, validate_password, validate_patient)
import photos

MAX_PATIENTS_PER_ACCOUNT = 10

CLINIC_INFO = {
    "name": "Clinic Queue",
    "specialization": "Internal Medicine",
    "service": "Consultation",
    "consultation_fee": 500,
    "hours": "Monday – Saturday, 8:00 AM – 5:00 PM",
}

# One shared in-memory queue for the whole clinic.
clinic_queue = ClinicQueue()


def visit_to_ticket(v):
    """Convert a visit row into the small dict we keep inside the queue."""
    return {
        "visit_id": v["visit_id"],
        "ticket_no": v["ticket_no"],
        "patient_id": v["patient_id"],
        "patient_name": v["full_name"],
        "service_name": v["service_name"],
        "priority_level": v["priority_level"],
        "concern": v.get("concern") or "",
        "time_in": v["time_in"],
    }


def load_queue_from_db():
    """Rebuild the queue from today's 'Waiting' visits (oldest first).
    This is how the queue survives an app restart."""
    clinic_queue.clear()
    for v in db.waiting_visits_today():
        clinic_queue.add(visit_to_ticket(v))

def register_template_helpers(app):
    @app.template_filter("age")
    def age_filter(birth_date):
        return compute_age(birth_date)

    @app.template_filter("short_name")
    def short_name_filter(name):
        return short_name(name)

    @app.template_filter("clock")
    def clock_filter(ts):
        if not ts:
            return "—"
        try:
            return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").strftime("%I:%M %p")
        except ValueError:
            return ts

    @app.template_filter("peso")
    def peso_filter(value):
        return f"₱{(value or 0):,.2f}"

    @app.context_processor
    def inject_globals():
        serving = db.current_consultation()
        return {
            "in_consultation_ticket": serving["ticket_no"] if serving else None,
            "today_text": datetime.now().strftime("%A, %B %d, %Y"),
            "waiting_total": clinic_queue.waiting_count(),
            "clinic": CLINIC_INFO,
            "user": g.get("user"),
            "password_rules": [(key, label) for key, label, _ok in PASSWORD_RULES],
        }

    @app.template_filter("photo_url")
    def photo_url_filter(u):
        return url_for("photo", filename=u["photo"]) if u and u.get("photo") else None

    @app.template_filter("status_class")
    def status_class_filter(status):
        return "status-" + (status or "").lower().replace(" ", "-")



# ------------------------------------------------------------ shared logic
def call_next_patient():
    """Shared logic for every 'Call Next' button. Returns (ok, message)."""
    serving = db.current_consultation()
    if serving:
        return False, f"{serving['ticket_no']} ({serving['full_name']}) is still in consultation. Mark it as Done first."
    while True:
        try:
            ticket = clinic_queue.call_next()            # <-- DSA: dequeue
        except QueueEmptyError:
            return False, "No patients waiting."
        if db.set_in_consultation(ticket["visit_id"]):           # persist the change
            return True, f"In consultation: {ticket['ticket_no']} - {ticket['patient_name']}."
        # ticket was changed elsewhere (stale); skip it and try the next one


def call_specific_patient(visit_id):
    """The 'Call' button on a queue row: call this patient now. Returns (ok, message)."""
    serving = db.current_consultation()
    if serving:
        return False, f"{serving['ticket_no']} ({serving['full_name']}) is still in consultation. Mark it as Done first."
    ticket = clinic_queue.take(visit_id)                 # <-- DSA: remove from the linked list
    if not ticket or not db.set_in_consultation(visit_id):
        return False, "That patient is no longer waiting."
    return True, f"In consultation: {ticket['ticket_no']} - {ticket['patient_name']}."


def issue_ticket(patient, concern, urgent=False):
    """Used by the front desk AND by patient accounts. Returns (ok, message).
    The clinic has ONE service (Consultation); the patient writes what they want checked."""
    concern, errors = validate_concern(concern)
    if errors:
        return False, errors[0]
    active = db.has_active_ticket(patient["patient_id"], db.today())          # BR-01
    if active:
        return False, f"{patient['full_name']} already has an active ticket today ({active})."

    priority = "Urgent" if urgent else patient["patient_type"]                # Type of Patient decides the lane
    if priority not in PRIORITY_LEVELS:
        priority = "Regular"
    is_priority = ClinicQueue.is_priority({"priority_level": priority})
    ticket_no = db.next_ticket_no(db.today(), is_priority)
    visit_id = db.create_visit(patient["patient_id"], priority, concern, ticket_no, CLINIC_INFO["consultation_fee"])

    clinic_queue.add(visit_to_ticket(db.get_visit(visit_id)))                 # <-- DSA: enqueue
    lane = "Priority" if is_priority else "Regular"
    return True, f"Ticket {ticket_no} issued to {patient['full_name']} ({lane} lane)."


def cancel_visit(visit_id):
    removed = clinic_queue.cancel(visit_id)                                   # <-- DSA: remove
    if db.set_cancelled(visit_id):
        return True, f"Ticket {removed['ticket_no'] if removed else ''} cancelled."
    return False, "Ticket not found or no longer waiting."


def password_confirmed():
    """Verification step: every UPDATE / DELETE form sends the user's password again
    (asked in a pop-up) so data is never changed by an accidental click."""
    pw = request.form.get("verify_password", "")
    return bool(pw) and check_password_hash(g.user["password_hash"], pw)


VERIFY_FAILED = "Verification failed: enter your correct password to confirm the change. Nothing was changed."


def back(default_endpoint):
    target = request.form.get("next") or request.args.get("next")
    if target and target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(url_for(default_endpoint))


def register_routes(app):
    @app.route("/", endpoint="root_home")
    def root_home():
        # Redirect logged-in users to their dashboard, otherwise to login
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.errorhandler(404)
    def page_not_found(error):
        # url_for("home") now resolves safely to "/"
        return render_template("404.html", home_url=url_for("root_home")), 404

    # ============================================================ ADMIN
    @app.route("/dashboard")
    @login_required("admin")
    def dashboard():
        return render_template(
            "dashboard.html",
            stats=db.today_stats(),
            serving=db.current_consultation(),
            upcoming=clinic_queue.upcoming(5),               # <-- DSA: traverse
            priority_count=clinic_queue.priority_lane.size(),
            regular_count=clinic_queue.regular_lane.size(),
        )

    # ------------------------------------------------------------ PATIENTS (CRUD)
    @app.route("/patients")
    @login_required("admin", "doctor")
    def patients():
        search = request.args.get("q", "")
        edit_id = request.args.get("edit", type=int) if g.user["role"] == "admin" else None
        form = db.get_patient(edit_id) if edit_id else None
        if edit_id and not form:
            flash("Patient not found.", "error")
        return render_template("patients.html", patients=db.list_patients(search), search=search,
                               form=form or {}, errors=[], sex_options=SEX_OPTIONS,
                               patient_types=SELECTABLE_TYPES, senior_age=SENIOR_AGE)

    @app.route("/patients/<int:patient_id>")
    @login_required("admin", "doctor")
    def patient_detail(patient_id):
        """Click a patient -> Patient History: profile + every visit (JOIN visits + patients)."""
        patient = db.get_patient_with_account(patient_id)
        if not patient:
            flash("Patient not found.", "error")
            return redirect(url_for("patients"))
        date_from = request.args.get("date_from", "")
        date_to = request.args.get("date_to", "")
        back_url = request.args.get("back") or ""
        if not back_url.startswith("/") or back_url.startswith("//"):
            back_url = url_for("patients")
        return render_template("patient_detail.html", patient=patient,
                               visits=db.patient_all_visits(patient_id, date_from, date_to),
                               summary=db.patient_summary(patient_id),
                               active=db.active_visit(patient_id, db.today()),
                               date_from=date_from, date_to=date_to, back_url=back_url)

    @app.route("/patients/save", methods=["POST"])
    @login_required("admin")
    def save_patient():
        patient_id = request.form.get("patient_id", type=int)
        data, errors = validate_patient(request.form)

        if patient_id and not db.get_patient(patient_id):
            errors.append("Patient not found. It may have been deleted.")
        if not errors and db.patient_exists(data["full_name"], data["birth_date"], exclude_id=patient_id):
            errors.append("This patient is already registered (same name and birth date).")
        if not errors and patient_id and not password_confirmed():          # verify before UPDATE
            errors.append(VERIFY_FAILED)

        if errors:
            data["patient_id"] = patient_id
            return render_template("patients.html", patients=db.list_patients(), search="",
                                   form=data, errors=errors, sex_options=SEX_OPTIONS,
                                   patient_types=SELECTABLE_TYPES, senior_age=SENIOR_AGE), 400
        try:
            if patient_id:
                db.update_patient(patient_id, data)
                flash(f"Patient '{data['full_name']}' updated.", "success")
            else:
                new_id = db.add_patient(data)
                flash(f"Patient '{data['full_name']}' saved (ID {new_id}).", "success")
        except sqlite3.IntegrityError as e:
            flash(f"Database rejected the record: {e}", "error")
        return redirect(url_for("patients"))

    @app.route("/patients/<int:patient_id>/delete", methods=["POST"])
    @login_required("admin")
    def delete_patient(patient_id):
        patient = db.get_patient(patient_id)
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
        elif not patient:
            flash("Patient not found.", "error")
        elif db.patient_visit_count(patient_id) > 0:
            flash(f"Cannot delete {patient['full_name']}: this patient has visit records.", "error")
        else:
            try:
                db.delete_patient(patient_id)
                flash(f"Patient '{patient['full_name']}' deleted.", "success")
            except sqlite3.IntegrityError:
                flash("Cannot delete: this patient has visit records.", "error")
        return redirect(url_for("patients"))

    # ------------------------------------------------------------ QUEUE / FRONT DESK
    @app.route("/queue")
    @login_required("admin")
    def queue_page():
        return render_template(
            "queue.html",
            patients=db.list_patients(),
            selected_patient=request.args.get("patient_id", type=int),
            priority_list=clinic_queue.priority_lane.to_list(),
            regular_list=clinic_queue.regular_lane.to_list(),
            next_ticket=clinic_queue.peek_next(),            # <-- DSA: peek
            serving=db.current_consultation(),
        )

    @app.route("/queue/add", methods=["POST"])
    @login_required("admin")
    def add_to_queue():
        patient_id = request.form.get("patient_id", type=int)
        patient = db.get_patient(patient_id) if patient_id else None
        if not patient:
            flash("Please select a valid patient.", "error")
            return redirect(url_for("queue_page"))
        ok, msg = issue_ticket(patient, request.form.get("concern", ""), request.form.get("urgent") == "on")
        flash(msg, "success" if ok else "error")
        return redirect(url_for("queue_page"))

    @app.route("/queue/call-next", methods=["POST"])
    @login_required("admin", "doctor")
    def call_next():
        ok, msg = call_next_patient()
        flash(msg, "success" if ok else "error")
        return back("root_home")

    @app.route("/queue/<int:visit_id>/call", methods=["POST"])
    @login_required("admin", "doctor")
    def call_patient(visit_id):
        ok, msg = call_specific_patient(visit_id)
        flash(msg, "success" if ok else "error")
        return back("root_home")

    @app.route("/queue/<int:visit_id>/done", methods=["POST"])
    @login_required("admin")
    def admin_mark_done(visit_id):
        """Front desk can finish the consultation too (the doctor's notes stay optional here)."""
        visit = db.get_visit(visit_id)
        if not visit or not db.set_done(visit_id, None):
            flash("That patient is not in consultation.", "error")
            return back("queue_page")
        flash(f"{visit['ticket_no']} - {visit['full_name']} marked as Done.", "success")
        if request.form.get("and_next"):
            ok, msg = call_next_patient()
            flash(msg, "success" if ok else "info")
        return back("queue_page")

    @app.route("/queue/<int:visit_id>/cancel", methods=["POST"])
    @login_required("admin")
    def cancel_ticket(visit_id):
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
            return back("queue_page")
        ok, msg = cancel_visit(visit_id)
        flash(msg, "success" if ok else "error")
        return back("queue_page")

    # ------------------------------------------------------------ USER ACCOUNTS
    @app.route("/users")
    @login_required("admin")
    def users():
        return render_template("users.html", users=db.list_users(), form={}, errors=[], roles=STAFF_ROLES)

    @app.route("/users/add", methods=["POST"])
    @login_required("admin")
    def add_user():
        form, errors = validate_account_details(request.form)
        form["role"] = request.form.get("role", "")
        errors += validate_password(request.form.get("password", ""), request.form.get("confirm", ""))
        if form["role"] not in STAFF_ROLES:
            errors.append("Role must be Admin or Doctor.")
        if not errors and db.username_taken(form["username"]):
            errors.append("Username is already taken.")
        if not errors and form["email"] and db.email_taken(form["email"]):
            errors.append("Email is already used by another account.")
        if errors:
            return render_template("users.html", users=db.list_users(), form=form, errors=errors,
                                   roles=STAFF_ROLES), 400
        db.create_user(form["username"], generate_password_hash(request.form.get("password", "")),
                       form["role"], form["full_name"], form["email"], form["contact_no"])
        flash(f"{form['role'].title()} account '{form['username']}' created.", "success")
        return redirect(url_for("users"))

    @app.route("/users/<int:user_id>/toggle", methods=["POST"])
    @login_required("admin")
    def toggle_user(user_id):
        target = db.get_user(user_id)
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
        elif not target:
            flash("Account not found.", "error")
        elif target["user_id"] == g.user["user_id"]:
            flash("You cannot deactivate your own account.", "error")
        else:
            db.set_user_active(user_id, not target["is_active"])
            flash(f"Account '{target['username']}' {'deactivated' if target['is_active'] else 'activated'}.", "success")
        return redirect(url_for("users"))

    @app.route("/users/<int:user_id>/reset-password", methods=["POST"])
    @login_required("admin")
    def reset_password(user_id):
        target = db.get_user(user_id)
        new_pw = request.form.get("new_password", "")
        errors = validate_password(new_pw, new_pw)
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
        elif not target:
            flash("Account not found.", "error")
        elif errors:
            flash(errors[0], "error")
        else:
            db.set_password(user_id, generate_password_hash(new_pw))
            flash(f"Password of '{target['username']}' was reset.", "success")
        return redirect(url_for("users"))

    @app.route("/users/<int:user_id>/delete", methods=["POST"])
    @login_required("admin")
    def delete_user(user_id):
        target = db.get_user(user_id)
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
        elif not target:
            flash("Account not found.", "error")
        elif target["user_id"] == g.user["user_id"]:
            flash("You cannot delete your own account.", "error")
        else:
            db.delete_user(user_id)
            note = " (its patients are kept as walk-in records)" if target["role"] == "patient" else ""
            flash(f"Account '{target['username']}' deleted{note}.", "success")
        return redirect(url_for("users"))

    # ============================================================ DOCTOR
    @app.route("/doctor")
    @login_required("doctor")
    def doctor():
        serving = db.current_consultation()
        history = db.patient_history(serving["patient_id"], serving["visit_id"]) if serving else []
        return render_template("doctor.html", serving=serving, history=history,
                               upcoming=clinic_queue.upcoming(50),
                               waiting=clinic_queue.waiting_count(),
                               stats=db.today_stats())

    @app.route("/doctor/<int:visit_id>/done", methods=["POST"])
    @login_required("doctor")
    def mark_done(visit_id):
        notes = request.form.get("notes", "").strip()[:1000] or None     # notes are optional
        if not db.set_done(visit_id, notes):
            flash("This visit is not currently being served.", "error")
            return redirect(url_for("doctor"))
        visit = db.get_visit(visit_id)
        flash(f"{visit['ticket_no']} - {visit['full_name']} marked as Done.", "success")
        if request.form.get("and_next"):
            ok, msg = call_next_patient()
            flash(msg, "success" if ok else "info")
        return redirect(url_for("doctor"))

    # ============================================================ ADMIN + DOCTOR
    @app.route("/records")
    @login_required("admin", "doctor")
    def records():
        f = {
            "date_from": request.args.get("date_from", ""),
            "date_to": request.args.get("date_to", ""),
            "status": request.args.get("status", ""),
            "name": request.args.get("name", "").strip(),
        }
        if f["status"] and f["status"] not in STATUSES:
            f["status"] = ""
        rows = db.search_visits(**f)
        summary = {
            "count": len(rows),
            "done": sum(1 for r in rows if r["status"] == "Done"),
            "income": sum(r["fee"] for r in rows if r["status"] == "Done"),
        }
        return render_template("records.html", rows=rows, f=f, summary=summary, statuses=STATUSES)

    @app.route("/records/<int:visit_id>/delete", methods=["POST"])
    @login_required("admin")
    def delete_record(visit_id):
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
        elif db.delete_visit(visit_id):
            flash("Cancelled ticket deleted.", "success")
        else:
            flash("Only cancelled tickets can be deleted.", "error")
        return back("records")

    # ============================================================ PATIENT ACCOUNT (own data only)
    # Flow:  sign up  ->  register the patient(s)  ->  get a ticket for one of them
    # Every route below uses g.user["user_id"], so an account can never see or
    # change another account's patients or tickets.

    def ticket_status(visit, avg, serving):
        position = clinic_queue.position(visit["visit_id"]) if visit["status"] == "Waiting" else None
        ahead = (position - 1) if position else 0
        if position and serving:
            ahead += 1                      # the patient inside the doctor's room right now
        return {**visit, "position": position, "ahead": ahead, "est_wait": ahead * avg}

    @app.route("/me")
    @login_required("patient")
    def my_dashboard():
        my_patients = db.list_account_patients(g.user["user_id"])
        avg = db.avg_consult_minutes()
        serving = db.current_consultation()
        tickets = [ticket_status(v, avg, serving) for v in db.account_active_visits(g.user["user_id"], db.today())]
        busy = {t["patient_id"] for t in tickets}
        available = [dict(p, lane=priority_preview(p["patient_type"])) for p in my_patients
                     if p["patient_id"] not in busy]
        return render_template("my_dashboard.html", my_patients=my_patients, tickets=tickets,
                               available=available, avg=avg, serving=serving, doctor=db.get_doctor(),
                               selected=request.args.get("patient_id", type=int),
                               waiting=clinic_queue.waiting_count(), stats=db.today_stats())

    @app.route("/me/ticket", methods=["POST"])
    @login_required("patient")
    def my_get_ticket():
        patient_id = request.form.get("patient_id", type=int)
        patient = db.get_account_patient(g.user["user_id"], patient_id) if patient_id else None
        if not patient:
            flash("Please choose one of your registered patients. Register the patient first.", "error")
            return redirect(url_for("my_dashboard"))
        ok, msg = issue_ticket(patient, request.form.get("concern", ""))
        flash(msg, "success" if ok else "error")
        return redirect(url_for("my_dashboard"))

    @app.route("/me/ticket/<int:visit_id>/cancel", methods=["POST"])
    @login_required("patient")
    def my_cancel_ticket(visit_id):
        visit = db.get_visit(visit_id)
        owner = db.get_account_patient(g.user["user_id"], visit["patient_id"]) if visit else None
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
        elif not owner or visit["status"] != "Waiting":
            flash("You have no waiting ticket with that number.", "error")
        else:
            ok, msg = cancel_visit(visit_id)
            flash(msg, "success" if ok else "error")
        return redirect(url_for("my_dashboard"))

    @app.route("/me/patients")
    @login_required("patient")
    def my_patients():
        edit_id = request.args.get("edit", type=int)
        form = db.get_account_patient(g.user["user_id"], edit_id) if edit_id else None
        if edit_id and not form:
            flash("Patient not found in your account.", "error")
        return render_template("my_patients.html", patients=db.list_account_patients(g.user["user_id"]),
                               form=form or {}, errors=[], sex_options=SEX_OPTIONS,
                               patient_types=SELECTABLE_TYPES, senior_age=SENIOR_AGE,
                               preview=priority_preview)

    @app.route("/me/patients/save", methods=["POST"])
    @login_required("patient")
    def my_save_patient():
        account_id = g.user["user_id"]
        patient_id = request.form.get("patient_id", type=int)
        data, errors = validate_patient(request.form)
        existing = None

        if patient_id:                                   # editing: must be MY patient
            if not db.get_account_patient(account_id, patient_id):
                errors.append("Patient not found in your account.")
            elif not errors and db.patient_exists(data["full_name"], data["birth_date"], exclude_id=patient_id):
                errors.append("Another patient with the same name and birth date is already registered.")
            elif not errors and not password_confirmed():                  # verify before UPDATE
                errors.append(VERIFY_FAILED)
        elif not errors:                                 # adding
            if len(db.list_account_patients(account_id)) >= MAX_PATIENTS_PER_ACCOUNT:
                errors.append(f"An account can register up to {MAX_PATIENTS_PER_ACCOUNT} patients.")
            existing = db.find_patient(data["full_name"], data["birth_date"])
            if existing and existing["account_id"] == account_id:
                errors.append("This patient is already in your list.")
            elif existing and (existing["account_id"] or existing["contact_no"] != data["contact_no"]):
                errors.append("This patient is already registered at the clinic. "
                              "Please ask the front desk to link the record to your account.")

        if errors:
            data["patient_id"] = patient_id
            return render_template("my_patients.html", patients=db.list_account_patients(account_id),
                                   form=data, errors=errors, sex_options=SEX_OPTIONS,
                                   patient_types=SELECTABLE_TYPES, senior_age=SENIOR_AGE,
                                   preview=priority_preview), 400
        if patient_id:
            db.update_patient(patient_id, data)
            flash(f"{data['full_name']} updated ({data['patient_type']} · {priority_preview(data['patient_type'])}).",
                  "success")
            return redirect(url_for("my_patients"))
        if existing:                                     # walk-in record with the same contact: link it
            db.link_patient(existing["patient_id"], account_id)
            new_id = existing["patient_id"]
            flash(f"We found {existing['full_name']}'s clinic record and added it to your account.", "success")
        else:
            new_id = db.add_patient(data, account_id=account_id)
            flash(f"{data['full_name']} registered as {data['patient_type']} "
                  f"({priority_preview(data['patient_type'])}). You can now get a ticket.", "success")
        return redirect(url_for("my_dashboard", patient_id=new_id))

    @app.route("/me/patients/<int:patient_id>/delete", methods=["POST"])
    @login_required("patient")
    def my_delete_patient(patient_id):
        patient = db.get_account_patient(g.user["user_id"], patient_id)
        if not password_confirmed():
            flash(VERIFY_FAILED, "error")
        elif not patient:
            flash("Patient not found in your account.", "error")
        elif db.patient_visit_count(patient_id) > 0:
            flash(f"Cannot remove {patient['full_name']}: this patient already has visit records.", "error")
        else:
            db.delete_patient(patient_id)
            flash(f"{patient['full_name']} removed.", "success")
        return redirect(url_for("my_patients"))

    @app.route("/me/visits")
    @login_required("patient")
    def my_visits():
        return render_template("my_visits.html", visits=db.account_visits(g.user["user_id"]))

    # ============================================================ EVERYONE LOGGED IN
    @app.route("/profile", methods=["GET", "POST"])
    @login_required()
    def profile():
        """My Account (all roles): full name, username, email, contact number,
        change password and profile photo. EVERY change asks for the password first."""
        form, errors, pw_errors = dict(g.user), [], []
        if request.method == "POST":
            action = request.form.get("action")
            if action == "details":
                form, errors = validate_account_details(request.form, require_contact=(g.user["role"] == "patient"))
                uid = g.user["user_id"]
                if not errors and db.username_taken(form["username"], exclude_user_id=uid):
                    errors.append("Username is already taken.")
                if not errors and form["email"] and db.email_taken(form["email"], exclude_user_id=uid):
                    errors.append("Email is already used by another account.")
                if not errors and not password_confirmed():
                    errors.append(VERIFY_FAILED)
                if not errors:
                    db.update_account(uid, form)
                    flash("Account details updated.", "success")
                    return redirect(url_for("profile"))
            elif action == "password":
                # the "current password" field IS the verification for this form
                pw_errors = validate_password(request.form.get("new_password", ""), request.form.get("confirm", ""))
                if not check_password_hash(g.user["password_hash"], request.form.get("current_password", "")):
                    pw_errors.insert(0, "Current password is wrong. Nothing was changed.")
                if not pw_errors:
                    db.set_password(g.user["user_id"], generate_password_hash(request.form.get("new_password")))
                    flash("Password changed.", "success")
                    return redirect(url_for("profile"))
                form = dict(g.user)
        count = len(db.list_account_patients(g.user["user_id"])) if g.user["role"] == "patient" else None
        status = 400 if (errors or pw_errors) else 200
        return render_template("profile.html", form=form, errors=errors, pw_errors=pw_errors,
                               patient_count=count), status

    @app.route("/profile/photo", methods=["POST"])
    @login_required()
    def upload_photo():
        folder = app.config["UPLOAD_FOLDER"]
        try:
            filename = photos.save_avatar(request.files.get("photo"), folder, g.user["user_id"])
        except photos.PhotoError as e:
            flash(str(e), "error")
            return redirect(url_for("profile"))
        old = g.user.get("photo")
        db.set_photo(g.user["user_id"], filename)
        photos.delete_avatar(folder, old)
        flash("Profile photo updated.", "success")
        return redirect(url_for("profile"))

    @app.route("/profile/photo/remove", methods=["POST"])
    @login_required()
    def remove_photo():
        if g.user.get("photo"):
            photos.delete_avatar(app.config["UPLOAD_FOLDER"], g.user["photo"])
            db.set_photo(g.user["user_id"], None)
            flash("Profile photo removed.", "success")
        return redirect(url_for("profile"))

    @app.route("/photo/<path:filename>")
    @login_required()
    def photo(filename):
        if "/" in filename or "\\" in filename or filename.startswith("."):
            abort(404)
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename, max_age=3600)

    @app.errorhandler(413)
    def too_large(_e):
        flash("Photo is too large (max 2 MB).", "error")
        return redirect(url_for("profile"))

    # ============================================================ PUBLIC (TV screen)
    @app.route("/display")
    def display():
        return render_template("display.html")

    @app.route("/api/in-consultation")
    def api_in_consultation():
        serving = db.current_consultation()
        return jsonify({
            "ticket_no": serving["ticket_no"] if serving else None,
            "name": short_name(serving["full_name"]) if serving else None,
            "service": CLINIC_INFO["service"] if serving else None,
            "next": [t["ticket_no"] for t in clinic_queue.upcoming(3)],
            "waiting": clinic_queue.waiting_count(),
            "time": datetime.now().strftime("%I:%M:%S %p"),
        })

    @app.errorhandler(404)
    def not_found(_e):
        flash("Page not found.", "error")
        return redirect(url_for("root_home"))

def create_app(db_path=None, reset=False, upload_folder=None):
    if db_path:
        db.set_db_path(db_path)
    if reset or not os.path.exists(db.DB_PATH):
        db.init_db(with_seed=True)

    app = Flask(__name__)
    app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
    app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024          # uploads: 3 MB request limit

    default_upload_folder = (
        os.path.join("/tmp", "uploads", "avatars")
        if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
        else os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads", "avatars")
    )
    app.config["UPLOAD_FOLDER"] = upload_folder or os.environ.get("UPLOAD_FOLDER", default_upload_folder)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    load_queue_from_db()
    register_template_helpers(app)
    register_auth_routes(app)
    register_routes(app)
    return app

app = create_app()


if __name__ == "__main__":
    application = create_app()
    application.run(debug=True)

