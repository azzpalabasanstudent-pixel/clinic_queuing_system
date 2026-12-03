"""
validators.py  -  INPUT VALIDATION

Each function returns (clean_data, errors). If errors is not empty,
nothing is saved and the messages are shown to the user.
"""
import re
from datetime import date, datetime

SEX_OPTIONS = ("Male", "Female")
PATIENT_TYPES = ("Regular", "PWD", "Pregnant", "Senior")   # "Type of Patient"
SELECTABLE_TYPES = PATIENT_TYPES
SENIOR_AGE = 60                                            # Philippine senior citizen age
PRIORITY_LEVELS = ("Regular", "PWD", "Pregnant", "Senior", "Urgent")
STATUSES = ("Waiting", "In Consultation", "Done", "Cancelled")

NAME_RE = re.compile(r"^[A-Za-zÑñ .'\-]{2,100}$")
CONTACT_RE = re.compile(r"^09\d{9}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_patient(form):
    errors = []
    data = {
        "full_name": " ".join(form.get("full_name", "").split()),
        "birth_date": form.get("birth_date", "").strip(),
        "sex": form.get("sex", "").strip(),
        "contact_no": form.get("contact_no", "").strip().replace(" ", "").replace("-", ""),
        "address": form.get("address", "").strip(),
        "patient_type": form.get("patient_type", "Regular").strip() or "Regular",
    }

    if not data["full_name"]:
        errors.append("Full name is required.")
    elif not NAME_RE.match(data["full_name"]):
        errors.append("Full name must contain letters only (2-100 characters).")

    if not data["birth_date"]:
        errors.append("Birth date is required.")
    else:
        try:
            bdate = datetime.strptime(data["birth_date"], "%Y-%m-%d").date()
            if bdate > date.today():
                errors.append("Birth date cannot be in the future.")
            elif bdate.year < 1900:
                errors.append("Birth date is too far in the past.")
        except ValueError:
            errors.append("Birth date must be a valid date (YYYY-MM-DD).")

    if data["sex"] not in SEX_OPTIONS:
        errors.append("Please select sex.")

    if not data["contact_no"]:
        errors.append("Contact number is required.")
    elif not CONTACT_RE.match(data["contact_no"]):
        errors.append("Contact number must be 11 digits and start with 09 (e.g. 09171234567).")

    if not data["address"]:
        errors.append("Address is required.")
    elif len(data["address"]) > 200:
        errors.append("Address is too long (max 200 characters).")

    if data["patient_type"] not in PATIENT_TYPES:
        errors.append("Please select a valid Type of Patient.")

    # ---- Type of Patient must match the patient's details ----
    age = compute_age(data["birth_date"]) if not any("Birth date" in e for e in errors) else None
    if age != "" and age is not None:
        if data["patient_type"] == "Senior" and age < SENIOR_AGE:
            errors.append(f"Senior is only for patients aged {SENIOR_AGE} and above (this patient is {age}).")
        elif data["patient_type"] == "Regular" and age >= SENIOR_AGE:
            data["patient_type"] = "Senior"          # a 60+ patient is never left in the regular lane
    if data["patient_type"] == "Pregnant" and data["sex"] == "Male":
        errors.append("Pregnant can only be selected for female patients.")

    return data, errors


def priority_preview(patient_type):
    """Text shown to users so they know which lane the patient will join."""
    return "Priority lane" if patient_type in ("Senior", "PWD", "Pregnant") else "Regular lane"


USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{4,30}$")
STAFF_ROLES = ("admin", "doctor")


# Shown on the page as a live checklist AND checked here on the server.
PASSWORD_RULES = [
    ("length", "At least 8 characters", lambda p: len(p) >= 8),
    ("upper", "One uppercase letter (A-Z)", lambda p: any(c.isupper() for c in p)),
    ("lower", "One lowercase letter (a-z)", lambda p: any(c.islower() for c in p)),
    ("number", "One number (0-9)", lambda p: any(c.isdigit() for c in p)),
]


def validate_password(password, confirm):
    missing = [label for _key, label, ok in PASSWORD_RULES if not ok(password)]
    errors = []
    if missing:
        errors.append("Password must contain: " + ", ".join(m.lower() for m in missing) + ".")
    elif password != confirm:
        errors.append("Passwords do not match.")
    return errors


def validate_account(form):
    """Username + password fields used by sign-up and 'add staff'."""
    data = {
        "username": form.get("username", "").strip(),
        "password": form.get("password", ""),
        "confirm": form.get("confirm", ""),
    }
    errors = []
    if not USERNAME_RE.match(data["username"]):
        errors.append("Username must be 4-30 characters (letters, numbers, _ or .).")
    errors += validate_password(data["password"], data["confirm"])
    return data, errors


def validate_concern(text):
    """What the patient wants to have checked (required for every ticket)."""
    concern = " ".join((text or "").split())
    if not concern:
        return concern, ["Please write what the patient wants to have checked."]
    if len(concern) > 300:
        return concern, ["Concern is too long (max 300 characters)."]
    return concern, []


def validate_account_details(form, require_contact=False):
    """My Account / Sign up: name, username, email, contact number."""
    data = {
        "full_name": " ".join(form.get("full_name", "").split()),
        "username": form.get("username", "").strip(),
        "email": form.get("email", "").strip().lower(),
        "contact_no": form.get("contact_no", "").strip().replace(" ", "").replace("-", ""),
    }
    errors = []
    if not data["full_name"]:
        errors.append("Full name is required.")
    elif not NAME_RE.match(data["full_name"]):
        errors.append("Full name must contain letters only (2-100 characters).")
    if not USERNAME_RE.match(data["username"]):
        errors.append("Username must be 4-30 characters (letters, numbers, _ or .).")
    if require_contact and not data["email"]:
        errors.append("Email is required.")
    elif data["email"] and (len(data["email"]) > 120 or not EMAIL_RE.match(data["email"])):
        errors.append("Please enter a valid email address.")
    if require_contact and not data["contact_no"]:
        errors.append("Contact number is required.")
    elif data["contact_no"] and not CONTACT_RE.match(data["contact_no"]):
        errors.append("Contact number must be 11 digits and start with 09 (e.g. 09171234567).")
    return data, errors


def compute_age(birth_date):
    try:
        b = datetime.strptime(birth_date, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return ""
    t = date.today()
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def short_name(full_name):
    """'Juan Dela Cruz' -> 'Juan C.' (privacy on the public display)."""
    parts = (full_name or "").split()
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."
