"""FoodRescue AI - Flask backend (Python + SQLite)."""
import math
import os
import re
import sqlite3
import time
from functools import wraps

from flask import Flask, Response, g, jsonify, render_template, render_template_string, request

app = Flask(__name__)
DB = os.environ.get("FOODRESCUE_DB", os.path.join(os.path.dirname(__file__), "foodrescue.db"))
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")  # change this before deploying!

AREAS = {  # area -> (lat, lng): all 38 Tamil Nadu districts (district headquarters) + Chennai localities
    "Ariyalur": (11.14, 79.08),
    "Chengalpattu": (12.69, 79.98),
    "Chennai": (13.08, 80.27),
    "Coimbatore": (11.00, 76.96),
    "Cuddalore": (11.75, 79.77),
    "Dharmapuri": (12.13, 78.16),
    "Dindigul": (10.37, 77.98),
    "Erode": (11.34, 77.72),
    "Kallakurichi": (11.74, 78.96),
    "Kancheepuram": (12.83, 79.70),
    "Kanniyakumari": (8.18, 77.43),
    "Karur": (10.96, 78.08),
    "Krishnagiri": (12.52, 78.21),
    "Madurai": (9.93, 78.12),
    "Mayiladuthurai": (11.10, 79.65),
    "Nagapattinam": (10.77, 79.84),
    "Namakkal": (11.22, 78.17),
    "Nilgiris": (11.41, 76.69),
    "Perambalur": (11.23, 78.88),
    "Pudukkottai": (10.38, 78.82),
    "Ramanathapuram": (9.37, 78.83),
    "Ranipet": (12.93, 79.33),
    "Salem": (11.66, 78.15),
    "Sivaganga": (9.85, 78.48),
    "Tenkasi": (8.96, 77.31),
    "Thanjavur": (10.79, 79.14),
    "Theni": (10.01, 77.48),
    "Thoothukudi": (8.76, 78.13),
    "Tiruchirappalli": (10.79, 78.70),
    "Tirunelveli": (8.73, 77.70),
    "Tirupathur": (12.50, 78.57),
    "Tiruppur": (11.11, 77.34),
    "Tiruvallur": (13.14, 79.91),
    "Tiruvannamalai": (12.23, 79.07),
    "Tiruvarur": (10.77, 79.64),
    "Vellore": (12.92, 79.13),
    "Viluppuram": (11.94, 79.49),
    "Virudhunagar": (9.59, 77.96),
    "T. Nagar": (13.042, 80.234), "Adyar": (13.006, 80.257), "Anna Nagar": (13.085, 80.210),
    "Velachery": (12.981, 80.218), "Tambaram": (12.925, 80.127),
}
DISTRICTS = set(list(AREAS)[:38])
SOURCES = {"Hotel", "Function", "Home"}
ORG_TYPES = {"Orphanage", "Old-age home", "NGO", "Charity"}
STEP_SECONDS = 4  # demo: a donation moves to the next status every 4 seconds

SAMPLE_ORGS = [  # fictional sample data
    ("Anbu Illam", "Orphanage", "T. Nagar", 13.050, 80.240, 45, "Lunch, dinner"),
    ("Nizhal Old Age Home", "Old-age home", "Adyar", 13.001, 80.250, 35, "Soft veg food"),
    ("Pasi Theerpom Trust", "NGO", "Anna Nagar", 13.090, 80.215, 150, "Any cooked meals"),
    ("Karunai Kudil", "Charity", "Velachery", 12.975, 80.222, 80, "Rice, tiffin"),
    ("Udhavum Karangal Demo Hub", "NGO", "Tambaram", 12.930, 80.120, 120, "Meals, groceries"),
    ("Thulir Children Home", "Orphanage", "Adyar", 13.012, 80.262, 60, "Veg meals, fruits"),
]


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def init_db():
    conn = sqlite3.connect(DB)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS organizations(
        id INTEGER PRIMARY KEY, name TEXT, type TEXT, area TEXT, lat REAL, lng REAL,
        capacity INTEGER, need TEXT, phone TEXT, sample INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS donations(
        id INTEGER PRIMARY KEY, created REAL, source TEXT, donor_name TEXT, phone TEXT, area TEXT,
        food TEXT, qty INTEGER, org_id INTEGER, mode INTEGER);
    """)
    if conn.execute("SELECT COUNT(*) FROM organizations").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO organizations(name,type,area,lat,lng,capacity,need,sample) VALUES(?,?,?,?,?,?,?,1)", SAMPLE_ORGS)
    for name, (lat, lng) in AREAS.items():
        if name in DISTRICTS and not conn.execute("SELECT 1 FROM organizations WHERE area=?", (name,)).fetchone():
            conn.execute("INSERT INTO organizations(name,type,area,lat,lng,capacity,need,sample) VALUES(?,?,?,?,?,?,?,1)",
                         (f"Sample Care Home {name}", "Charity", name, lat, lng, 60, "Cooked meals (sample data)"))
    conn.commit()
    conn.close()


def km(a, b):
    lat = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111, (a[1] - b[1]) * 111 * math.cos(lat))


def clean(value, limit=80):
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def to_int(value, low, high):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if low <= n <= high else None


def bad(msg):
    return jsonify(error=msg), 400


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/areas")
def areas():
    return jsonify(list(AREAS))


@app.post("/api/match")
def match():
    data = request.get_json(silent=True) or {}
    area, qty = data.get("area"), to_int(data.get("qty"), 1, 5000)
    if area not in AREAS or qty is None:
        return bad("Choose a valid area and number of people.")
    me, out = AREAS[area], []
    for o in db().execute("SELECT * FROM organizations"):
        d = km(me, (o["lat"], o["lng"]))
        out.append(dict(id=o["id"], name=o["name"], type=o["type"], area=o["area"], km=round(d, 1),
                        minutes=math.ceil(d * 3 + 5), capacity=o["capacity"], need=o["need"],
                        score=d + abs(o["capacity"] - qty) / 20))
    out.sort(key=lambda x: x["score"])  # AI match: nearest organization whose need fits the quantity
    return jsonify(out)


@app.post("/api/organizations")
def add_org():
    d = request.get_json(silent=True) or {}
    name, need, phone = clean(d.get("name")), clean(d.get("need"), 120), clean(d.get("phone"), 10)
    cap = to_int(d.get("capacity"), 1, 5000)
    if not name or d.get("type") not in ORG_TYPES or d.get("area") not in AREAS or cap is None or not need:
        return bad("Please fill all organization details correctly.")
    if not re.fullmatch(r"\d{10}", phone):
        return bad("Phone number must be 10 digits.")
    lat, lng = AREAS[d["area"]]
    db().execute("INSERT INTO organizations(name,type,area,lat,lng,capacity,need,phone) VALUES(?,?,?,?,?,?,?,?)",
                 (name, d["type"], d["area"], lat, lng, cap, need, phone))
    db().commit()
    return jsonify(ok=True), 201


def steps_for(mode):
    return (["Request sent", "Organization accepted", "Organization on the way to you", "Food picked up",
             "Delivered and confirmed"] if mode else
            ["Request sent", "Organization accepted", "You started the delivery", "On the way to organization",
             "Delivered and confirmed"])


@app.post("/api/donations")
def add_donation():
    d = request.get_json(silent=True) or {}
    name, food, phone = clean(d.get("name")), clean(d.get("food")), clean(d.get("phone"), 10)
    qty, mode = to_int(d.get("qty"), 1, 5000), to_int(d.get("mode"), 0, 1)
    org = db().execute("SELECT id FROM organizations WHERE id=?", (to_int(d.get("org_id"), 1, 10**9),)).fetchone()
    if not (name and food and qty and mode is not None and org and d.get("area") in AREAS and d.get("source") in SOURCES):
        return bad("Please fill all donation details correctly.")
    if not re.fullmatch(r"\d{10}", phone):
        return bad("Phone number must be 10 digits.")
    cur = db().execute(
        "INSERT INTO donations(created,source,donor_name,phone,area,food,qty,org_id,mode) VALUES(?,?,?,?,?,?,?,?,?)",
        (time.time(), d["source"], name, phone, d["area"], food, qty, org["id"], mode))
    db().commit()
    return jsonify(id=cur.lastrowid), 201


@app.get("/api/donations/<int:did>")
def donation(did):
    r = db().execute("""SELECT d.*, o.name AS org_name, o.area AS org_area FROM donations d
                        JOIN organizations o ON o.id=d.org_id WHERE d.id=?""", (did,)).fetchone()
    if not r:
        return bad("Donation not found.")
    step = min(4, int((time.time() - r["created"]) // STEP_SECONDS))
    return jsonify(id=r["id"], food=r["food"], qty=r["qty"], source=r["source"], mode=r["mode"],
                   org=r["org_name"], org_area=r["org_area"], step=step, steps=steps_for(r["mode"]))


def need_admin(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        auth = request.authorization
        if not auth or auth.username != ADMIN_USER or auth.password != ADMIN_PASSWORD:
            return Response("Admin login required", 401, {"WWW-Authenticate": 'Basic realm="FoodRescue admin"'})
        return fn(*a, **kw)
    return wrapper


ADMIN_HTML = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>FoodRescue admin</title><body style="font-family:sans-serif;max-width:1000px;margin:20px auto;padding:0 16px">
<h1>FoodRescue admin</h1><h2>Donations ({{ donations|length }})</h2><div style="overflow-x:auto"><table border=1 cellpadding=6>
<tr><th>#</th><th>Source</th><th>Donor</th><th>Phone</th><th>Food</th><th>People</th><th>Organization</th><th>Delivery</th></tr>
{% for r in donations %}<tr><td>{{r.id}}</td><td>{{r.source}}</td><td>{{r.donor_name}}</td><td>{{r.phone}}</td><td>{{r.food}}</td>
<td>{{r.qty}}</td><td>{{r.org}}</td><td>{{'Organization pickup' if r.mode else 'Donor'}}</td></tr>{% endfor %}</table></div>
<h2>Organizations ({{ orgs|length }})</h2><div style="overflow-x:auto"><table border=1 cellpadding=6>
<tr><th>#</th><th>Name</th><th>Type</th><th>Area</th><th>Capacity</th><th>Need</th><th>Phone</th><th>Sample?</th></tr>
{% for o in orgs %}<tr><td>{{o.id}}</td><td>{{o.name}}</td><td>{{o.type}}</td><td>{{o.area}}</td><td>{{o.capacity}}</td>
<td>{{o.need}}</td><td>{{o.phone or ''}}</td><td>{{'yes' if o.sample else ''}}</td></tr>{% endfor %}</table></div>"""


@app.get("/admin")
@need_admin
def admin():
    donations = db().execute("""SELECT d.*, o.name AS org FROM donations d JOIN organizations o ON o.id=d.org_id
                                ORDER BY d.id DESC""").fetchall()
    orgs = db().execute("SELECT * FROM organizations ORDER BY id").fetchall()
    return render_template_string(ADMIN_HTML, donations=donations, orgs=orgs)


init_db()

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
