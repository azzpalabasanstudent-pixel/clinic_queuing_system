"""IM tests - login/roles, CRUD, validation and business rules through the web app.
Matches the test matrix in the README. Run: python -m pytest -v
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as app_module  # noqa: E402
import db  # noqa: E402

VALID = {"full_name": "Test Patient", "birth_date": "1995-01-01", "sex": "Male",
         "contact_no": "09998887777", "address": "Brgy. Test", "patient_type": "Regular"}
ACCOUNTS = {"admin": ("admin", "admin123"), "doctor": ("doctor", "doctor123"),
            "maria": ("maria", "patient123"), "juan": ("juan", "patient123")}


@pytest.fixture
def client(tmp_path):
    application = app_module.create_app(db_path=str(tmp_path / "test.db"), reset=True,
                                        upload_folder=str(tmp_path / "avatars"))
    application.config["TESTING"] = True
    return application.test_client()


def login(client, who):
    client.post("/logout")
    username, password = ACCOUNTS[who]
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=True)


PW = {"admin": "admin123", "doctor": "doctor123", "maria": "patient123", "juan": "patient123"}


def verified(who, data=None):
    """Form data + the password the verification pop-up sends."""
    return {**(data or {}), "verify_password": PW[who]}


def count(sql, params=()):
    return db.query(sql, params, one=True)["n"]


# ------------------------------------------------------------ LOGIN & ROLES
def test_A01_login_success_goes_to_role_home(client):
    assert b"Next in line" in login(client, "admin").data
    assert b"Call Next Patient" in login(client, "doctor").data
    assert b"Get a queue ticket" in login(client, "maria").data


def test_A02_wrong_password(client):
    r = client.post("/login", data={"username": "admin", "password": "nope"})
    assert r.status_code == 401 and b"Wrong username or password" in r.data


def test_A03_pages_need_login(client):
    r = client.get("/patients")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_A04_patient_cannot_open_staff_pages(client):
    login(client, "maria")
    for url in ["/dashboard", "/patients", "/patients/1", "/queue", "/records", "/users", "/doctor"]:
        r = client.get(url)
        assert r.status_code == 302 and "/login" not in r.headers["Location"], url


def test_A05_doctor_cannot_edit_or_manage(client):
    login(client, "doctor")
    assert client.get("/queue").status_code == 302
    assert client.get("/users").status_code == 302
    client.post("/patients/save", data=VALID)
    assert count("SELECT COUNT(*) n FROM patients WHERE contact_no = ?", ("09998887777",)) == 0
    assert client.get("/patients").status_code == 200        # but can view


def test_A06_signup_creates_account_only(client):
    data = {"full_name": "Liza Cruz", "username": "liza", "email": "liza@mail.test", "contact_no": "09181112222", "password": "Secret123", "confirm": "Secret123"}
    r = client.post("/signup", data=data, follow_redirects=True)
    assert b"register the patient" in r.data                     # sent to My Patients
    user = db.get_user_by_username("liza")
    assert user["role"] == "patient" and db.list_account_patients(user["user_id"]) == []


def test_A07_must_register_patient_before_ticket(client):
    client.post("/signup", data={"full_name": "Liza Cruz", "username": "liza", "email": "liza@mail.test", "contact_no": "09181112222", "password": "Secret123", "confirm": "Secret123"})
    r = client.get("/me")
    assert b"Register a patient" in r.data and b"Who is the ticket for" not in r.data
    r = client.post("/me/ticket", data={"patient_id": 1, "concern": "check-up"}, follow_redirects=True)
    assert b"Register the patient first" in r.data                # cannot use someone else's patient


def test_A08_signup_errors(client):
    data = {"full_name": "X Y", "username": "admin", "password": "123", "confirm": "456"}
    r = client.post("/signup", data=data)
    assert r.status_code == 400 and b"at least 8 characters" in r.data
    data = {"full_name": "X Y", "username": "admin", "email": "x@mail.test", "contact_no": "09181112222", "password": "Secret123", "confirm": "Secret123"}
    assert b"Username is already taken" in client.post("/signup", data=data).data


def test_A09_register_child_then_get_ticket(client):
    login(client, "maria")
    child = {**VALID, "full_name": "Ella Santos", "birth_date": "2019-04-04", "sex": "Female"}
    r = client.post("/me/patients/save", data=child, follow_redirects=True)
    assert b"Ella Santos registered as Regular" in r.data
    pid = db.find_patient("Ella Santos", "2019-04-04")["patient_id"]
    r = client.post("/me/ticket", data={"patient_id": pid, "concern": "check-up"}, follow_redirects=True)
    assert b"Ticket R-003 issued to Ella Santos" in r.data
    assert b"Patients ahead" in r.data


def test_A10_account_sees_only_own_patients_visits(client):
    login(client, "juan")
    r = client.get("/me/visits")
    assert b"Viral URTI" in r.data            # Juan's own note
    assert b"amlodipine" not in r.data        # Maria's note


def test_A11_deactivated_user_cannot_login(client):
    login(client, "admin")
    juan = db.get_user_by_username("juan")
    client.post(f"/users/{juan['user_id']}/toggle", data=verified("admin"))
    r = login(client, "juan")
    assert b"deactivated" in r.data


def test_A12_change_password(client):
    login(client, "juan")
    client.post("/profile", data={"action": "password", "current_password": "patient123",
                                  "new_password": "Newpass123", "confirm": "Newpass123"})
    client.post("/logout")
    r = client.post("/login", data={"username": "juan", "password": "Newpass123"}, follow_redirects=True)
    assert b"Welcome" in r.data


# ------------------------------------------------------------ CRUD (admin)
def test_T01_create_valid_patient(client):
    login(client, "admin")
    r = client.post("/patients/save", data=VALID, follow_redirects=True)
    assert b"saved" in r.data
    assert count("SELECT COUNT(*) n FROM patients WHERE contact_no = ?", ("09998887777",)) == 1


def test_T02_missing_required_field(client):
    login(client, "admin")
    before = count("SELECT COUNT(*) n FROM patients")
    r = client.post("/patients/save", data={**VALID, "full_name": ""})
    assert r.status_code == 400 and b"Full name is required" in r.data
    assert count("SELECT COUNT(*) n FROM patients") == before


def test_T03_duplicate_patient_rejected(client):
    login(client, "admin")
    r = client.post("/patients/save", data={**VALID, "full_name": "Juan Dela Cruz", "birth_date": "1990-05-14"})
    assert r.status_code == 400 and b"already registered" in r.data


def test_T04_invalid_contact_and_future_birthdate(client):
    login(client, "admin")
    r = client.post("/patients/save", data={**VALID, "contact_no": "12345", "birth_date": "2999-01-01"})
    assert b"must be 11 digits" in r.data and b"cannot be in the future" in r.data


def test_T05_search_and_join_report(client):
    login(client, "admin")
    assert b"Maria Santos" in client.get("/patients?q=Maria").data
    assert b"Viral URTI" in client.get("/records?name=Juan").data   # notes come from the JOIN


def test_T06_update_patient(client):
    login(client, "admin")
    data = {**db.get_patient(1), "address": "New Address, SF"}
    client.post("/patients/save", data=verified("admin", data))
    assert db.get_patient(1)["address"] == "New Address, SF"


def test_T07_update_nonexistent_id(client):
    login(client, "admin")
    r = client.post("/patients/save", data={**VALID, "patient_id": 9999})
    assert b"Patient not found" in r.data


def test_T08_delete_blocked_by_fk(client):
    login(client, "admin")
    r = client.post("/patients/1/delete", data=verified("admin"), follow_redirects=True)
    assert b"has visit records" in r.data
    assert db.get_patient(1) is not None


def test_T09_delete_patient_without_visits(client):
    login(client, "admin")
    client.post("/patients/save", data=VALID)
    pid = db.query("SELECT patient_id FROM patients WHERE contact_no = ?", ("09998887777",), one=True)["patient_id"]
    client.post(f"/patients/{pid}/delete", data=verified("admin"))
    assert db.get_patient(pid) is None


# ------------------------------------------------------------ QUEUE (DSA in the app)
def test_T10_priority_served_first(client):
    login(client, "admin")
    client.post("/queue/call-next")
    assert db.current_consultation()["ticket_no"] == "P-001"


def test_T11_one_active_ticket_per_day(client):
    login(client, "admin")
    r = client.post("/queue/add", data={"patient_id": 2, "concern": "check-up"}, follow_redirects=True)
    assert b"already has an active ticket" in r.data


def test_T12_full_flow_and_empty_queue(client):
    login(client, "admin")
    client.post("/queue/add", data={"patient_id": 3, "concern": "cough"})
    login(client, "doctor")
    for _ in range(5):
        client.post("/queue/call-next")
        v = db.current_consultation()
        client.post(f"/doctor/{v['visit_id']}/done", data={"notes": "ok"})
    r = client.post("/queue/call-next", follow_redirects=True)
    assert b"No patients waiting" in r.data
    assert db.today_stats()["served"] == 5


def test_T13_cannot_call_next_while_serving(client):
    login(client, "doctor")
    client.post("/queue/call-next")
    r = client.post("/queue/call-next", follow_redirects=True)
    assert b"Mark it as Done first" in r.data


def test_T14_cancel_ticket(client):
    login(client, "admin")
    v = db.waiting_visits_today()[0]
    client.post(f"/queue/{v['visit_id']}/cancel", data=verified("admin"))
    assert db.get_visit(v["visit_id"])["status"] == "Cancelled"
    assert all(t["visit_id"] != v["visit_id"] for t in app_module.clinic_queue.upcoming(10))


def test_T15_concern_is_required(client):
    login(client, "juan")
    r = client.post("/me/ticket", data={"patient_id": 13, "concern": "   "}, follow_redirects=True)
    assert b"write what the patient wants to have checked" in r.data
    assert db.active_visit(13, db.today()) is None


def test_T16_patient_cancels_own_ticket(client):
    login(client, "maria")                     # Maria has P-001 waiting today
    v = db.active_visit(2, db.today())
    client.post(f"/me/ticket/{v['visit_id']}/cancel", data=verified("maria"))
    assert db.active_visit(2, db.today()) is None


# ------------------------------------------------------------ PRIORITY FROM PATIENT DATA
def test_P01_senior_set_automatically_from_age(client):
    login(client, "juan")
    lola = {**VALID, "full_name": "Pilar Dela Cruz", "birth_date": "1950-01-01", "sex": "Female", "patient_type": "Regular"}
    client.post("/me/patients/save", data=lola)
    p = db.find_patient("Pilar Dela Cruz", "1950-01-01")
    assert p["patient_type"] == "Senior"          # 60+ patient never left in the regular lane
    r = client.post("/me/ticket", data={"patient_id": p["patient_id"], "concern": "check-up"}, follow_redirects=True)
    assert b"Priority lane" in r.data and b"P-003" in r.data


def test_P02_senior_rejected_if_under_60(client):
    login(client, "admin")
    r = client.post("/patients/save", data={**VALID, "patient_type": "Senior"})
    assert r.status_code == 400 and b"aged 60 and above" in r.data


def test_P03_pregnant_only_for_female(client):
    login(client, "juan")
    r = client.post("/me/patients/save", data={**VALID, "sex": "Male", "patient_type": "Pregnant"})
    assert r.status_code == 400 and b"only be selected for female" in r.data


def test_P04_pwd_goes_to_priority_lane(client):
    login(client, "juan")
    client.post("/me/patients/save", data={**VALID, "patient_type": "PWD"})
    pid = db.find_patient(VALID["full_name"], VALID["birth_date"])["patient_id"]
    r = client.post("/me/ticket", data={"patient_id": pid, "concern": "check-up"}, follow_redirects=True)
    assert b"Priority lane" in r.data


def test_P05_family_tickets_and_shared_contact(client):
    login(client, "juan")                      # Juan, Miguel and Lourdes share one contact number
    for pid in (1, 13, 14):
        client.post("/me/ticket", data={"patient_id": pid, "concern": "check-up"})
    assert len(db.account_active_visits(db.get_user_by_username("juan")["user_id"], db.today())) == 3
    assert db.active_visit(14, db.today())["priority_level"] == "Senior"


def test_P06_cannot_touch_other_accounts_patients(client):
    login(client, "juan")
    r = client.post("/me/ticket", data={"patient_id": 2, "concern": "check-up"}, follow_redirects=True)   # Maria
    assert b"Register the patient first" in r.data
    v = db.active_visit(2, db.today())
    client.post(f"/me/ticket/{v['visit_id']}/cancel", data=verified("juan"))
    assert db.active_visit(2, db.today()) is not None          # Maria's ticket untouched
    assert client.get("/me/patients?edit=2", follow_redirects=True).data.count(b"Maria Santos") == 0


def test_P07_link_walk_in_record(client):
    login(client, "maria")
    pedro = {"full_name": "Pedro Reyes", "birth_date": "1988-11-02", "sex": "Male", "contact_no": "09171234503",
             "address": "x", "patient_type": "Regular"}
    r = client.post("/me/patients/save", data=pedro, follow_redirects=True)
    assert b"found Pedro Reyes" in r.data
    assert db.get_patient(3)["account_id"] == db.get_user_by_username("maria")["user_id"]
    assert count("SELECT COUNT(*) n FROM patients") == 14       # no duplicate


def test_P08_already_registered_elsewhere(client):
    login(client, "maria")                     # Juan's son is already under Juan's account
    miguel = {"full_name": "Miguel Dela Cruz", "birth_date": "2018-03-10", "sex": "Male",
              "contact_no": "09171234501", "address": "x", "patient_type": "Regular"}
    r = client.post("/me/patients/save", data=miguel)
    assert r.status_code == 400 and b"already registered at the clinic" in r.data


def test_pages_load_for_each_role(client):
    pages = {"admin": ["/dashboard", "/patients", "/patients/1", "/queue", "/records", "/users", "/profile"],
             "doctor": ["/doctor", "/patients", "/patients/1", "/records", "/profile"],
             "maria": ["/me", "/me/patients", "/me/visits", "/profile"]}
    for who, urls in pages.items():
        login(client, who)
        for url in urls:
            assert client.get(url).status_code == 200, (who, url)
    client.post("/logout")
    for url in ["/login", "/signup", "/display", "/api/in-consultation"]:
        assert client.get(url).status_code == 200, url


# ------------------------------------------------------------ NEW: type of patient, account, history
def test_N01_senior_selectable_and_fee_recorded(client):
    login(client, "admin")
    data = {**VALID, "full_name": "Ben Lim", "birth_date": "1958-02-02", "patient_type": "Senior"}
    client.post("/patients/save", data=data)
    p = db.find_patient("Ben Lim", "1958-02-02")
    assert p["patient_type"] == "Senior"
    client.post("/queue/add", data={"patient_id": p["patient_id"], "concern": "Blood sugar check"})
    v = db.active_visit(p["patient_id"], db.today())
    assert v["ticket_no"].startswith("P-") and v["concern"] == "Blood sugar check" and v["fee"] == 500


def test_N02_patient_history_for_admin_and_doctor(client):
    for who in ("admin", "doctor"):
        login(client, who)
        r = client.get("/patients/1")
        assert b"Juan Dela Cruz" in r.data and b"Viral URTI" in r.data and b"Recovered" in r.data


def test_N03_patient_history_date_filter(client):
    login(client, "doctor")
    r = client.get("/patients/1?date_from=2026-11-27&date_to=2026-11-27")
    assert b"Recovered" in r.data and b"Viral URTI" not in r.data


def test_N04_history_back_link_is_safe(client):
    login(client, "doctor")
    r = client.get("/patients/1?back=//evil.example")
    assert b"//evil.example" not in r.data


def test_N05_history_not_found(client):
    login(client, "admin")
    r = client.get("/patients/999", follow_redirects=True)
    assert b"Patient not found" in r.data


def test_N06_my_account_change_details(client):
    login(client, "juan")
    r = client.post("/profile", data=verified("juan", {"action": "details", "full_name": "Juan P. Dela Cruz", "username": "juanp",
                                      "email": "juanp@mail.test", "contact_no": "09998887777"}), follow_redirects=True)
    assert b"Account details updated" in r.data
    u = db.get_user_by_username("juanp")
    assert u["full_name"] == "Juan P. Dela Cruz" and u["email"] == "juanp@mail.test" and u["contact_no"] == "09998887777"


def test_N07_my_account_validation(client):
    login(client, "juan")
    r = client.post("/profile", data={"action": "details", "full_name": "Juan", "username": "maria",
                                      "email": "bad-email", "contact_no": "123"})
    assert r.status_code == 400 and b"valid email" in r.data and b"11 digits" in r.data
    r = client.post("/profile", data=verified("juan", {"action": "details", "full_name": "Juan", "username": "maria",
                                      "email": "maria@mail.test", "contact_no": "09171234501"}))
    assert b"Username is already taken" in r.data


def test_N08_staff_can_edit_own_account(client):
    login(client, "doctor")
    client.post("/profile", data=verified("doctor", {"action": "details", "full_name": "Dr. Andrea M. Reyes",
                                                     "username": "doctor", "email": "", "contact_no": ""}))
    assert db.get_user_by_username("doctor")["full_name"] == "Dr. Andrea M. Reyes"


def test_N09_signup_requires_email_and_contact(client):
    r = client.post("/signup", data={"full_name": "Ana Cruz", "username": "anacruz", "email": "", "contact_no": "",
                                     "password": "Secret123", "confirm": "Secret123"})
    assert r.status_code == 400 and b"Email is required" in r.data and b"Contact number is required" in r.data


def test_N10_services_page_removed(client):
    login(client, "admin")
    r = client.get("/services", follow_redirects=True)
    assert b"Page not found" in r.data



# ------------------------------------------------------------ VERIFY BEFORE UPDATE, PHOTO, PASSWORD RULES
def test_V01_update_without_password_is_refused(client):
    login(client, "admin")
    data = {**db.get_patient(1), "address": "Changed by accident"}
    r = client.post("/patients/save", data=data)                               # no verify_password
    assert r.status_code == 400 and b"Verification failed" in r.data
    assert db.get_patient(1)["address"] != "Changed by accident"


def test_V02_wrong_password_is_refused(client):
    login(client, "juan")
    r = client.post("/profile", data={"action": "details", "full_name": "Hacker", "username": "juan",
                                      "email": "juan@mail.test", "contact_no": "09171234501",
                                      "verify_password": "wrong"})
    assert b"Verification failed" in r.data
    assert db.get_user_by_username("juan")["full_name"] == "Juan Dela Cruz"


def test_V03_delete_and_cancel_need_password(client):
    login(client, "admin")
    client.post("/patients/save", data=VALID)
    pid = db.find_patient(VALID["full_name"], VALID["birth_date"])["patient_id"]
    client.post(f"/patients/{pid}/delete")                                    # no password
    assert db.get_patient(pid) is not None
    v = db.waiting_visits_today()[0]
    client.post(f"/queue/{v['visit_id']}/cancel")                              # no password
    assert db.get_visit(v["visit_id"])["status"] == "Waiting"


def test_V04_account_patient_edit_needs_password(client):
    login(client, "juan")
    miguel = {**db.get_patient(13), "address": "New address"}
    client.post("/me/patients/save", data=miguel)
    assert db.get_patient(13)["address"] != "New address"
    client.post("/me/patients/save", data=verified("juan", miguel))
    assert db.get_patient(13)["address"] == "New address"


def test_V05_new_patient_registration_does_not_need_password(client):
    login(client, "juan")                    # creating is not an update: no pop-up
    r = client.post("/me/patients/save", data={**VALID, "full_name": "Nina Dela Cruz", "birth_date": "2015-05-05",
                                               "sex": "Female"}, follow_redirects=True)
    assert b"registered as Regular" in r.data


def test_W01_password_rules(client):
    from validators import validate_password
    assert validate_password("short", "short")
    assert "uppercase" in validate_password("alllower123", "alllower123")[0]
    assert "number" in validate_password("NoNumbersHere", "NoNumbersHere")[0]
    assert validate_password("Good1234", "Good1234") == []
    assert validate_password("Good1234", "Good12345") == ["Passwords do not match."]


def test_W02_password_rules_checklist_shown(client):
    r = client.get("/signup")
    assert b"Password must contain" in r.data and b"One uppercase letter" in r.data


def _png_bytes():
    from io import BytesIO
    from PIL import Image
    buf = BytesIO()
    Image.new("RGB", (400, 300), (15, 118, 110)).save(buf, "PNG")
    buf.seek(0)
    return buf


def test_U01_upload_photo(client):
    from io import BytesIO
    login(client, "juan")
    r = client.post("/profile/photo", data=verified("juan", {"photo": (_png_bytes(), "me.png")}),
                    content_type="multipart/form-data", follow_redirects=True)
    assert b"Profile photo updated" in r.data
    user = db.get_user_by_username("juan")
    assert user["photo"] and user["photo"].endswith(".jpg")
    img = client.get(f"/photo/{user['photo']}")
    assert img.status_code == 200 and img.data[:2] == b"\xff\xd8"           # saved as a real JPEG
    from PIL import Image
    assert Image.open(BytesIO(img.data)).size == (256, 256)                    # cropped + resized


def test_U02_photo_rejects_fake_image_no_password_needed(client):
    from io import BytesIO
    login(client, "juan")
    r = client.post("/profile/photo", data=verified("juan", {"photo": (BytesIO(b"<script>alert(1)</script>"), "x.png")}),
                    content_type="multipart/form-data", follow_redirects=True)
    assert b"not a valid image" in r.data
    r = client.post("/profile/photo", data=verified("juan", {"photo": (BytesIO(b"MZ..."), "virus.exe")}),
                    content_type="multipart/form-data", follow_redirects=True)
    assert b"JPG, PNG or WEBP" in r.data
    assert db.get_user_by_username("juan")["photo"] is None
    r = client.post("/profile/photo", data={"photo": (_png_bytes(), "me.png")},      # no password: allowed
                    content_type="multipart/form-data", follow_redirects=True)
    assert b"Profile photo updated" in r.data
    assert db.get_user_by_username("juan")["photo"]


def test_U03_remove_photo(client):
    login(client, "juan")
    client.post("/profile/photo", data=verified("juan", {"photo": (_png_bytes(), "me.png")}),
                content_type="multipart/form-data")
    client.post("/profile/photo/remove", data=verified("juan"))
    assert db.get_user_by_username("juan")["photo"] is None


def test_U04_photo_path_traversal_blocked(client):
    login(client, "juan")
    for url in ("/photo/../app.py", "/photo/..%2Fapp.py", "/photo/%2E%2E/app.py"):
        r = client.get(url)
        assert r.status_code in (302, 404) and b"import" not in r.data, url   # never serves source files


def test_R01_in_consultation_wording(client):
    login(client, "doctor")
    client.post("/queue/call-next")
    assert db.current_consultation()["status"] == "In Consultation"
    r = client.get("/doctor")
    assert b"In Consultation" in r.data and b"Now serving" not in r.data and b"Now Serving" not in r.data
    assert b"IN CONSULTATION" in client.get("/display").data



# ------------------------------------------------------------ CALL A PATIENT / ADMIN MARK AS DONE
def test_C01_doctor_calls_specific_patient(client):
    login(client, "doctor")
    r_ticket = next(v for v in db.waiting_visits_today() if v["ticket_no"] == "R-002")
    r = client.post(f"/queue/{r_ticket['visit_id']}/call", follow_redirects=True)
    assert b"In consultation: R-002" in r.data
    assert db.current_consultation()["ticket_no"] == "R-002"
    assert all(t["visit_id"] != r_ticket["visit_id"] for t in app_module.clinic_queue.upcoming(10))


def test_C02_cannot_call_while_someone_in_consultation(client):
    login(client, "doctor")
    client.post("/queue/call-next")
    other = db.waiting_visits_today()[0]
    r = client.post(f"/queue/{other['visit_id']}/call", follow_redirects=True)
    assert b"Mark it as Done first" in r.data
    assert db.get_visit(other["visit_id"])["status"] == "Waiting"


def test_C03_doctor_done_without_notes(client):
    login(client, "doctor")
    client.post("/queue/call-next")
    v = db.current_consultation()
    client.post(f"/doctor/{v['visit_id']}/done", data={"notes": "", "and_next": "1"})
    assert db.get_visit(v["visit_id"])["status"] == "Done"
    assert db.current_consultation() is not None                 # next patient already called


def test_C04_admin_mark_as_done_and_call_next(client):
    login(client, "admin")
    client.post("/queue/call-next")
    first = db.current_consultation()
    r = client.get("/queue")
    assert b"Mark as Done" in r.data and b"Done &amp; Call Next" in r.data
    assert b"Mark as Done" in client.get("/dashboard").data
    client.post(f"/queue/{first['visit_id']}/done", data={"and_next": "1"})
    assert db.get_visit(first["visit_id"])["status"] == "Done"
    second = db.current_consultation()
    assert second and second["visit_id"] != first["visit_id"]
    client.post(f"/queue/{second['visit_id']}/done")
    assert db.current_consultation() is None


def test_C05_patient_cannot_call_or_finish(client):
    login(client, "juan")
    v = db.waiting_visits_today()[0]
    client.post(f"/queue/{v['visit_id']}/call")
    assert db.get_visit(v["visit_id"])["status"] == "Waiting"
