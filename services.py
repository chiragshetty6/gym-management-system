"""Data and business rules shared by the browser pages and JSON API."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from db import execute, get_db, query


class InputError(Exception):
    """A readable validation error for the user."""


# Field definitions are shared by HTML forms and server-side validation.
# All SQL identifiers below are fixed by this program, never user input.
def field(name, label, kind="text", **options):
    return {"name": name, "label": label, "kind": kind, **options}


RESOURCES = {
    "members": {
        "title": "Members", "singular": "member",
        "fields": [
            field("name", "Full name", max=100),
            field("email", "Email address", "email", max=120),
            field("phone", "Phone number", "tel", max=25),
            field("join_date", "Join date", "date"),
            field("trainer_id", "Assigned trainer", "select", source="trainers", optional=True),
        ],
        "columns": [("id", "ID"), ("name", "Name"), ("email", "Email"), ("phone", "Phone"),
                    ("join_date", "Joined"), ("trainer_name", "Trainer")],
        "sql": """SELECT m.*, t.name AS trainer_name FROM members m
                  LEFT JOIN trainers t ON t.id = m.trainer_id""",
        "alias": "m",
    },
    "trainers": {
        "title": "Trainers", "singular": "trainer",
        "fields": [field("name", "Full name", max=100), field("phone", "Phone number", "tel", max=25),
                   field("specialization", "Specialization", max=100)],
        "columns": [("id", "ID"), ("name", "Name"), ("phone", "Phone"), ("specialization", "Specialization")],
        "sql": "SELECT t.* FROM trainers t", "alias": "t",
    },
    "plans": {
        "title": "Membership plans", "singular": "plan",
        "fields": [field("name", "Plan name", max=80),
                   field("duration_days", "Duration (days)", "integer"),
                   field("price", "Price (INR)", "money")],
        "columns": [("id", "ID"), ("name", "Plan name"), ("duration_days", "Days"), ("price", "Price")],
        "sql": "SELECT p.* FROM plans p", "alias": "p",
    },
    "memberships": {
        "title": "Memberships", "singular": "membership", "create_only": True,
        "fields": [field("member_id", "Member", "select", source="members"),
                   field("plan_id", "Plan", "select", source="plans"),
                   field("start_date", "Start date", "date")],
        "columns": [("id", "ID"), ("member_name", "Member"), ("plan_name", "Plan"),
                    ("start_date", "Starts"), ("end_date", "Expires"), ("fee", "Fee"),
                    ("paid", "Paid"), ("balance", "Balance"), ("status", "Status")],
        "sql": """SELECT s.*, m.name AS member_name, p.name AS plan_name,
                  COALESCE(pay.paid, 0) AS paid, s.fee - COALESCE(pay.paid, 0) AS balance,
                  CASE WHEN s.start_date > CURDATE() THEN 'Upcoming'
                       WHEN s.end_date < CURDATE() THEN 'Expired' ELSE 'Active' END AS status
                  FROM memberships s JOIN members m ON m.id = s.member_id
                  JOIN plans p ON p.id = s.plan_id
                  LEFT JOIN (SELECT membership_id, SUM(amount) AS paid FROM payments
                             GROUP BY membership_id) pay ON pay.membership_id = s.id""",
        "alias": "s",
    },
    "payments": {
        "title": "Payments", "singular": "payment",
        "fields": [field("membership_id", "Membership", "select", source="memberships"),
                   field("amount", "Amount (INR)", "money"),
                   field("payment_date", "Payment date", "date"),
                   field("method", "Payment method", "select", choices=["Cash", "UPI", "Card", "Bank transfer"])],
        "columns": [("id", "ID"), ("membership_id", "Membership ID"), ("member_name", "Member"),
                    ("amount", "Amount"), ("payment_date", "Date"), ("method", "Method")],
        "sql": """SELECT p.*, m.name AS member_name FROM payments p
                  JOIN memberships s ON s.id = p.membership_id JOIN members m ON m.id = s.member_id""",
        "alias": "p",
    },
    "attendance": {
        "title": "Attendance", "singular": "attendance entry",
        "fields": [field("member_id", "Member", "select", source="members"),
                   field("visit_date", "Visit date", "date")],
        "columns": [("id", "ID"), ("member_name", "Member"), ("visit_date", "Visit date")],
        "sql": """SELECT a.*, m.name AS member_name FROM attendance a
                  JOIN members m ON m.id = a.member_id""",
        "alias": "a",
    },
}


def list_rows(resource, search=""):
    config = RESOURCES[resource]
    rows = query(config["sql"] + f" ORDER BY {config['alias']}.id DESC")
    # A simple in-memory search is enough for a small learning project.
    if search:
        term = search.casefold()
        rows = [row for row in rows if any(
            term in str(row.get(key, "")).casefold() for key, _ in config["columns"]
        )]
    return rows


def get_row(resource, row_id):
    config = RESOURCES[resource]
    return query(config["sql"] + f" WHERE {config['alias']}.id = %s", (row_id,), one=True)


def form_fields(resource):
    fields = []
    for original in RESOURCES[resource]["fields"]:
        item = dict(original)
        if item["kind"] == "select":
            if "choices" in item:
                item["options"] = [(choice, choice) for choice in item["choices"]]
            else:
                source = item["source"]
                rows = list_rows(source)
                if source == "memberships":
                    item["options"] = [(r["id"], f'#{r["id"]} · {r["member_name"]} · Balance ₹{r["balance"]}') for r in rows]
                elif source == "plans":
                    item["options"] = [(r["id"], f'{r["name"]} · {r["duration_days"]} days · ₹{r["price"]}') for r in rows]
                else:
                    item["options"] = [(r["id"], f'{r["name"]} (#{r["id"]})') for r in rows]
        fields.append(item)
    return fields


def validate(resource, data):
    values = {}
    for f in RESOURCES[resource]["fields"]:
        name, label, kind = f["name"], f["label"], f["kind"]
        raw = data.get(name)
        value = "" if raw is None else str(raw).strip()
        if not value:
            if f.get("optional"):
                values[name] = None
                continue
            raise InputError(f"{label} is required.")
        try:
            if kind == "date":
                value = date.fromisoformat(value)
                if value.year < 1900 or value.year > 9998:
                    raise ValueError
            elif kind == "integer":
                value = int(value)
                if not 1 <= value <= 3650:
                    raise ValueError
            elif kind == "money":
                value = Decimal(value)
                if not value.is_finite() or not 0 < value <= Decimal("99999999.99"):
                    raise ValueError
                if value != value.quantize(Decimal("0.01")):
                    raise ValueError
            elif kind == "select" and "source" in f:
                value = int(value)
                if not 1 <= value <= 2147483647:
                    raise ValueError
                if not query(f"SELECT id FROM {f['source']} WHERE id=%s", (value,), one=True):
                    raise InputError(f"Selected {label.lower()} does not exist.")
            elif kind == "select":
                if value not in f["choices"]:
                    raise ValueError
            else:
                if len(value) > f["max"]:
                    raise InputError(f"{label} must be at most {f['max']} characters.")
                if kind == "email" and (value.count("@") != 1 or " " in value or
                                         not all(value.split("@")) or "." not in value.split("@")[1]):
                    raise ValueError
        except (ValueError, InvalidOperation, OverflowError):
            raise InputError(f"Enter a valid {label.lower()}.") from None
        values[name] = value
    return values


def save_row(resource, data, row_id=None):
    """Insert or update a record, applying the gym's business rules."""
    if row_id is not None and RESOURCES[resource].get("create_only"):
        raise InputError("Membership terms are fixed once created. Add a renewal instead.")
    values = validate(resource, data)

    if resource == "memberships":
        # Lock the member so simultaneous renewals cannot overlap.
        member = query("SELECT id FROM members WHERE id=%s FOR UPDATE", (values["member_id"],), one=True)
        if member is None:
            raise InputError("Member no longer exists.")
        plan = query("SELECT duration_days, price FROM plans WHERE id=%s FOR UPDATE",
                     (values["plan_id"],), one=True)
        if plan is None:
            raise InputError("Plan no longer exists.")
        try:
            end_date = values["start_date"] + timedelta(days=plan["duration_days"] - 1)
        except OverflowError:
            raise InputError("Membership end date is out of range.") from None
        overlap = query("""SELECT id FROM memberships WHERE member_id=%s AND start_date<=%s
                           AND end_date>=%s LIMIT 1 FOR UPDATE""",
                        (values["member_id"], end_date, values["start_date"]), one=True)
        if overlap:
            raise InputError("This member already has a membership overlapping those dates.")
        values["end_date"], values["fee"] = end_date, plan["price"]

    if resource == "payments":
        if values["payment_date"] > date.today():
            raise InputError("Payment date cannot be in the future.")
        # Lock the membership to serialize transactions against its balance.
        membership = query("SELECT fee FROM memberships WHERE id=%s FOR UPDATE",
                           (values["membership_id"],), one=True)
        if membership is None:
            raise InputError("Membership no longer exists.")
        existing = query("""SELECT amount FROM payments WHERE membership_id=%s AND id<>%s
                            FOR UPDATE""", (values["membership_id"], row_id or 0))
        paid = sum((p["amount"] for p in existing), Decimal("0.00"))
        if paid + values["amount"] > membership["fee"]:
            raise InputError(f"Payment exceeds the outstanding balance (₹{membership['fee'] - paid:.2f}).")

    if resource == "attendance":
        if values["visit_date"] > date.today():
            raise InputError("Attendance date cannot be in the future.")
        member = query("SELECT id FROM members WHERE id=%s FOR UPDATE", (values["member_id"],), one=True)
        if member is None:
            raise InputError("Member no longer exists.")
        active = query("""SELECT id FROM memberships WHERE member_id=%s
                          AND start_date<=%s AND end_date>=%s LIMIT 1 FOR UPDATE""",
                       (values["member_id"], values["visit_date"], values["visit_date"]), one=True)
        if not active:
            raise InputError("The member needs a membership valid on the visit date.")

    columns = list(values)
    if row_id is None:
        placeholders = ", ".join(["%s"] * len(columns))
        row_id = execute(f"INSERT INTO {resource} ({', '.join(columns)}) VALUES ({placeholders})",
                         tuple(values.values()))
    else:
        assignments = ", ".join(f"{name}=%s" for name in columns)
        execute(f"UPDATE {resource} SET {assignments} WHERE id=%s", (*values.values(), row_id))
    get_db().commit()
    return row_id


def delete_row(resource, row_id):
    # Attendance does not reference a particular membership; keep its history valid.
    if resource == "memberships":
        record = query("SELECT * FROM memberships WHERE id=%s", (row_id,), one=True)
        if record:
            query("SELECT id FROM members WHERE id=%s FOR UPDATE", (record["member_id"],), one=True)
            record = query("SELECT * FROM memberships WHERE id=%s FOR UPDATE", (row_id,), one=True)
        if record and query("""SELECT id FROM attendance WHERE member_id=%s
                              AND visit_date BETWEEN %s AND %s LIMIT 1 FOR UPDATE""",
                            (record["member_id"], record["start_date"], record["end_date"]), one=True):
            raise InputError("Cannot remove a membership with recorded attendance.")
    execute(f"DELETE FROM {resource} WHERE id=%s", (row_id,))
    get_db().commit()


def dashboard():
    stats = query("""SELECT
        (SELECT COUNT(*) FROM members) AS members,
        (SELECT COUNT(*) FROM trainers) AS trainers,
        (SELECT COUNT(DISTINCT member_id) FROM memberships
         WHERE CURDATE() BETWEEN start_date AND end_date) AS active,
        (SELECT COALESCE(SUM(amount),0) FROM payments
         WHERE YEAR(payment_date)=YEAR(CURDATE()) AND MONTH(payment_date)=MONTH(CURDATE())) AS revenue,
        (SELECT COUNT(*) FROM attendance WHERE visit_date=CURDATE()) AS visits""", one=True)
    expiring = query("""SELECT s.id, m.name, p.name AS plan_name, s.end_date,
                      DATEDIFF(s.end_date, CURDATE()) AS days_left
                      FROM memberships s JOIN members m ON s.member_id=m.id
                      JOIN plans p ON s.plan_id=p.id
                      WHERE s.start_date<=CURDATE() AND s.end_date BETWEEN CURDATE()
                      AND DATE_ADD(CURDATE(), INTERVAL 7 DAY)
                      ORDER BY s.end_date LIMIT 10""")
    return stats, expiring
