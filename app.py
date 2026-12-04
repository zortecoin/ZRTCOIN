import os, time, sqlite3, hashlib, hmac, json
from urllib.parse import parse_qsl
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__, static_folder="static")
CORS(app)
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
DB_PATH = os.environ.get("DB_PATH", "zrtcoin.db")
MAX_ENERGY = 1000
REGEN_PER_SEC = 1/3  # prototype default; tune to match chosen game balance
TAP_BASE = 1

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS players(
            user_id TEXT PRIMARY KEY, username TEXT, balance INTEGER NOT NULL DEFAULT 0,
            energy REAL NOT NULL DEFAULT 1000, tap_power INTEGER NOT NULL DEFAULT 1,
            energy_at REAL NOT NULL, updated_at REAL NOT NULL)""")

def validate_init_data(raw):
    # Telegram WebApp initData verification. Never trust initDataUnsafe on server.
    if not BOT_TOKEN or not raw:
        return None
    try:
        pairs = dict(parse_qsl(raw, keep_blank_values=True))
        received_hash = pairs.pop("hash", None)
        if not received_hash: return None
        data_check = "\n".join(f"{k}={v}" for k,v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, received_hash): return None
        user = json.loads(pairs.get("user", "{}"))
        if not user.get("id"): return None
        return user
    except Exception:
        return None

def player_for(user):
    now=time.time(); uid=str(user["id"])
    with db() as c:
        row=c.execute("SELECT * FROM players WHERE user_id=?", (uid,)).fetchone()
        if row is None:
            c.execute("INSERT INTO players(user_id,username,balance,energy,tap_power,energy_at,updated_at) VALUES(?,?,0,?,?,?,?)",
                      (uid, user.get("username",""), MAX_ENERGY, TAP_BASE, now, now))
            row=c.execute("SELECT * FROM players WHERE user_id=?", (uid,)).fetchone()
        elapsed=max(0, now-row["energy_at"])
        energy=min(MAX_ENERGY, row["energy"] + elapsed*REGEN_PER_SEC)
        c.execute("UPDATE players SET username=?,energy=?,energy_at=?,updated_at=? WHERE user_id=?",
                  (user.get("username",""), energy, now, now, uid))
        row=c.execute("SELECT * FROM players WHERE user_id=?", (uid,)).fetchone()
        return dict(row)

def require_user():
    user=validate_init_data(request.headers.get("X-Telegram-Init-Data",""))
    if not user:
        return None
    return user

@app.get("/")
def index():
    return send_from_directory("static", "index.html")

@app.get("/api/state")
def state():
    user=require_user()
    if not user: return jsonify(error="Telegram verification failed. Open via your bot."),401
    p=player_for(user)
    return jsonify(balance=p["balance"], energy=int(p["energy"]), max_energy=MAX_ENERGY,
                   tap_power=p["tap_power"], username=p["username"])

@app.post("/api/tap")
def tap():
    user=require_user()
    if not user: return jsonify(error="Unauthorized"),401
    p=player_for(user); now=time.time()
    with db() as c:
        row=c.execute("SELECT * FROM players WHERE user_id=?", (str(user["id"]),)).fetchone()
        energy=min(MAX_ENERGY, row["energy"]+max(0,now-row["energy_at"])*REGEN_PER_SEC)
        if energy < 1: return jsonify(error="Not enough energy"),400
        energy-=1
        balance=row["balance"]+row["tap_power"]
        c.execute("UPDATE players SET balance=?,energy=?,energy_at=?,updated_at=? WHERE user_id=?",
                  (balance,energy,now,now,str(user["id"])))
    return jsonify(balance=balance,energy=int(energy),tap_power=p["tap_power"])

@app.post("/api/upgrade")
def upgrade():
    user=require_user()
    if not user: return jsonify(error="Unauthorized"),401
    p=player_for(user)
    cost=100*(2**(p["tap_power"]-1))
    with db() as c:
        row=c.execute("SELECT * FROM players WHERE user_id=?", (str(user["id"]),)).fetchone()
        if row["balance"] < cost: return jsonify(error="Not enough ZRT"),400
        power=row["tap_power"]+1
        balance=row["balance"]-cost
        c.execute("UPDATE players SET balance=?,tap_power=?,updated_at=? WHERE user_id=?",
                  (balance,power,time.time(),str(user["id"])))
    return jsonify(balance=balance,tap_power=power,cost=cost)

@app.get("/api/leaderboard")
def leaderboard():
    user=require_user()
    if not user: return jsonify(error="Unauthorized"),401
    with db() as c:
        rows=c.execute("SELECT username,balance FROM players ORDER BY balance DESC LIMIT 20").fetchall()
    return jsonify(players=[dict(username=r["username"] or "Игрок",balance=r["balance"]) for r in rows])

@app.get("/health")
def health(): return {"ok":True}

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT","8000")))
