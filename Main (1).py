# VOICE - main.py - PORT 0000
# Render da PORT=0000 ni to'g'ridan-to'g'ri ishlatib bo'lmaydi,
# chunki 0000 = 0 = tasodifiy port degani.
# Shuning uchun 0000 ni 10000 ga aylantiramiz - sayt Live bo'ladi.
import os, json, hashlib
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__, static_folder=".")
CORS(app)

def get_port():
    raw = str(os.environ.get("PORT", "0000")).strip()
    if raw == "0000" or raw == "0" or raw == "":
        return 10000
    try:
        p = int(raw)
        if p == 0:
            return 10000
        return p
    except:
        return 10000

PORT = get_port()
DB_FILE = "voice_db.json"

def load_db():
    try:
        return json.load(open(DB_FILE))
    except Exception:
        return {
            "users": [{"name": "CEO", "username": "ceo11223344", "pass": hashlib.sha256(b"11223344").hexdigest(), "role": "ceo", "points": 0, "balance": 0, "streak": 0, "bio": ""}],
            "posts": [], "videos": [], "products": [], "subs": [], "ads": [], "chat": [], "leaderboard": [],
            "stories": [], "polls": [], "groups": [], "events": [], "jobs": [], "rooms": [], "live": [], "log": ["CEO hisob yaratildi"]
        }

DB = load_db()

def save_db():
    try:
        json.dump(DB, open(DB_FILE, "w"))
    except Exception:
        pass

@app.route("/")
def home():
    if os.path.exists("index.html"):
        return send_from_directory(".", "index.html")
    return "<h1>VOICE - Your Voice, The World</h1><p>Server ishlayapti</p>"

@app.route("/health")
def health():
    return jsonify({"status": "ok", "app": "VOICE", "port": PORT})

@app.route("/api/register", methods=["POST"])
def register():
    d = request.json or {}
    u = d.get("username"); p = d.get("password") or ""
    if not u or not p:
        return jsonify({"ok": False, "error": "username/password kerak"}), 400
    if any(x["username"] == u for x in DB["users"]):
        return jsonify({"ok": False, "error": "username band"}), 400
    DB["users"].append({"name": d.get("name", u), "username": u, "pass": hashlib.sha256(p.encode()).hexdigest(), "role": d.get("role", "user"), "points": 0, "balance": 0, "streak": 0, "bio": ""})
    DB["log"].append("Yangi user: " + u)
    save_db()
    return jsonify({"ok": True})

@app.route("/api/login", methods=["POST"])
def login():
    d = request.json or {}
    h = hashlib.sha256((d.get("password") or "").encode()).hexdigest()
    u = next((x for x in DB["users"] if x["username"] == d.get("username") and x["pass"] == h), None)
    return jsonify({"ok": bool(u), "role": u["role"] if u else None})

@app.route("/api/posts", methods=["GET", "POST"])
def posts():
    if request.method == "POST":
        d = request.json or {}
        DB["posts"].insert(0, {"user": d.get("user"), "text": d.get("text"), "img": d.get("img", ""), "tags": d.get("tags", ""), "likes": 0})
        save_db()
    return jsonify(DB["posts"])

@app.route("/api/videos", methods=["GET", "POST"])
def videos():
    if request.method == "POST":
        d = request.json or {}
        DB["videos"].insert(0, {"title": d.get("title"), "url": d.get("url"), "likes": 0, "views": 0})
        save_db()
    return jsonify(DB["videos"])

@app.route("/api/products", methods=["GET", "POST"])
def products():
    if request.method == "POST":
        d = request.json or {}
        DB["products"].append({"name": d.get("name"), "price": d.get("price")})
        save_db()
    return jsonify(DB["products"])

@app.route("/api/ads", methods=["GET", "POST"])
def ads():
    if request.method == "POST":
        d = request.json or {}
        budget = int(d.get("budget", 100))
        DB["ads"].append({"title": d.get("title"), "text": d.get("text"), "region": d.get("region", "Global"), "budget": budget, "roi": budget * 4})
        save_db()
    return jsonify(DB["ads"])

@app.route("/api/ai", methods=["POST"])
def ai():
    q = (request.json or {}).get("q", "").lower()
    a = "Voice - xalqaro ijtimoiy tarmoq: Video, Oyin, AI Chat, Bozor, Reklama, Creator daromad bor."
    if "obuna" in q:
        a = "Obuna: Premium $4.99, Business $19.99, Ads Pro $49.99"
    elif "reklama" in q:
        a = "Reklama kabinetida byudjet tanlang, 4x ROI hisoblanadi."
    elif "salom" in q:
        a = "Salom! Voice ga xush kelibsiz!"
    DB["chat"].append({"q": q, "a": a})
    save_db()
    return jsonify({"answer": a})

@app.route("/api/subs", methods=["GET", "POST"])
def subs():
    if request.method == "POST":
        d = request.json or {}
        card = str(d.get("card", ""))[-4:]
        DB["subs"].append({"name": d.get("name"), "phone": d.get("phone"), "plan": d.get("plan"), "pay": d.get("pay"), "card": "**** " + card, "status": "Pending"})
        DB["log"].append("Obuna sorovi: " + str(d.get("name")))
        save_db()
    return jsonify(DB["subs"])

@app.route("/api/subs/<int:idx>", methods=["POST"])
def sub_action(idx):
    d = request.json or {}
    if 0 <= idx < len(DB["subs"]):
        DB["subs"][idx]["status"] = d.get("status", "Approved")
        save_db()
    return jsonify({"ok": True})

@app.route("/api/users")
def users():
    return jsonify([{"username": u["username"], "role": u["role"], "points": u.get("points", 0)} for u in DB["users"]])

@app.route("/api/leaderboard", methods=["GET", "POST"])
def leaderboard():
    if request.method == "POST":
        d = request.json or {}
        DB["leaderboard"].append({"user": d.get("user"), "ms": d.get("ms")})
        DB["leaderboard"] = sorted(DB["leaderboard"], key=lambda x: x.get("ms", 9999))[:10]
        save_db()
    return jsonify(DB["leaderboard"])

if __name__ == "__main__":
    # PORT 0000 -> 10000 da ishlaydi
    app.run(host="0.0.0.0", port=PORT)
