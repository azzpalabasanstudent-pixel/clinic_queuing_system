"""
auth.py  -  LOGIN, SIGN UP, LOGOUT and ROLE-BASED ACCESS

Roles:
    admin   - clinic assistant / nurse: manages patients, queue, services, accounts
    doctor  - sees the current patient, writes notes, calls the next patient
    patient - sees ONLY their own ticket, queue position, visits and profile

Passwords are stored as salted hashes (werkzeug), never as plain text.
"""
import sqlite3
from functools import wraps

from flask import flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
from validators import validate_account_details, validate_password

HOME_BY_ROLE = {"admin": "dashboard", "doctor": "doctor", "patient": "my_dashboard"}


def login_required(*roles):
    """Protect a page. @login_required() = any logged-in user,
    @login_required('admin', 'doctor') = only those roles."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Please log in first.", "error")
                return redirect(url_for("login", next=request.path))
            if roles and g.user["role"] not in roles:
                flash("You don't have access to that page.", "error")
                return redirect(url_for("home"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def load_current_user():
    """Runs before every request: who is logged in?"""
    g.user = None
    user_id = session.get("user_id")
    if user_id:
        user = db.get_user(user_id)
        if user and user["is_active"]:
            g.user = user
        else:
            session.clear()


def safe_next(target):
    return target if target and target.startswith("/") and not target.startswith("//") else None


def register_auth_routes(app):
    app.before_request(load_current_user)

    @app.route("/")
    def home():
        if g.user is None:
            return redirect(url_for("login"))
        return redirect(url_for(HOME_BY_ROLE[g.user["role"]]))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("home"))
        username = ""
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            user = db.get_user_by_username(username)
            if not username or not password:
                flash("Please enter your username and password.", "error")
            elif user is None or not check_password_hash(user["password_hash"], password):
                flash("Wrong username or password.", "error")
            elif not user["is_active"]:
                flash("This account is deactivated. Please contact the clinic.", "error")
            else:
                session.clear()
                session["user_id"] = user["user_id"]
                flash(f"Welcome, {user['full_name']}!", "success")
                return redirect(safe_next(request.args.get("next")) or url_for(HOME_BY_ROLE[user["role"]]))
        return render_template("login.html", username=username), (401 if request.method == "POST" else 200)

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        """Step 1 of the patient flow: create an ONLINE ACCOUNT only.
        The account holder (patient, parent or guardian) then registers the
        actual patient(s) on the My Patients page before getting a ticket."""
        if g.user:
            return redirect(url_for("home"))
        form, errors = {}, []
        if request.method == "POST":
            form, errors = validate_account_details(request.form, require_contact=True)
            errors += validate_password(request.form.get("password", ""), request.form.get("confirm", ""))
            if not errors and db.username_taken(form["username"]):
                errors.append("Username is already taken.")
            if not errors and db.email_taken(form["email"]):
                errors.append("Email is already used by another account.")
            if not errors:
                try:
                    user_id = db.create_user(form["username"],
                                             generate_password_hash(request.form.get("password", "")),
                                             "patient", form["full_name"], form["email"], form["contact_no"])
                except sqlite3.IntegrityError:
                    errors.append("Username or email is already taken.")
                else:
                    session.clear()
                    session["user_id"] = user_id
                    flash("Account created! Next, register the patient you want to get a ticket for.", "success")
                    return redirect(url_for("my_patients"))
        return render_template("signup.html", form=form, errors=errors), (400 if errors else 200)

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))
