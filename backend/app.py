from flask import Flask, request, jsonify, session, render_template, redirect
from flask_cors import CORS
import sqlite3
import google.generativeai as genai
from PIL import Image
import io

# ================= APP SETUP =================
app = Flask(__name__)
app.secret_key = "secret123"
CORS(app, supports_credentials=True)

# ================= GEMINI CONFIG =================
genai.configure(api_key="AIzaSyC9vV0tsftJf6aMIByQpNKU7lSv0L8U2pw")

text_model = genai.GenerativeModel("models/gemini-flash-latest")
vision_model = genai.GenerativeModel("models/gemini-2.0-flash")

# ================= DATABASE =================
def get_db():
    con = sqlite3.connect("database.db")
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = get_db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message TEXT,
            reply TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    con.commit()
    con.close()

init_db()

# ================= KEYWORDS =================
KEYWORDS = {
    "fever": ["fever", "hot", "temperature"],
    "cough": ["cough", "cold"],
    "headache": ["headache", "migraine"],
    "stomach": ["stomach pain", "vomiting", "gas"],
    "breathing": ["breathless", "shortness of breath"]
}

def fallback_response(text):
    t = text.lower()
    for words in KEYWORDS.values():
        if any(w in t for w in words):
            return "Please take rest, drink fluids, and consult a doctor if symptoms persist."
    return "Please take rest and consult a healthcare professional if needed."

# ================= AUTH ROUTES =================
@app.route("/")
def root():
    return redirect("/login")

@app.route("/login")
def login_page():
    return render_template("login.html")

@app.route("/register")
def register_page():
    return render_template("register.html")

@app.route("/dashboard")
def dashboard_page():
    if "user_id" not in session:
        return redirect("/login")
    return render_template("dashboard.html")

@app.route("/register", methods=["POST"])
def register():
    d = request.json
    try:
        con = get_db()
        cur = con.cursor()
        cur.execute(
            "INSERT INTO users(username,password) VALUES (?,?)",
            (d["username"], d["password"])
        )
        con.commit()
        con.close()
        return jsonify({"status": "success"})
    except:
        return jsonify({"status": "exists"})

@app.route("/login", methods=["POST"])
def login():
    d = request.json
    con = get_db()
    cur = con.cursor()
    cur.execute(
        "SELECT id FROM users WHERE username=? AND password=?",
        (d["username"], d["password"])
    )
    user = cur.fetchone()
    con.close()

    if user:
        session["user_id"] = user["id"]
        return jsonify({"status": "success"})
    return jsonify({"status": "invalid"})
@app.route("/me")
def me():
    if "user_id" not in session:
        return jsonify({})
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT username FROM users WHERE id=?", (session["user_id"],))
    user = cur.fetchone()
    con.close()
    return jsonify({"username": user["username"]})


@app.route("/logout")
def logout():
    session.clear()
    return jsonify({"status": "logout"})

# ================= TEXT ANALYSIS =================
@app.route("/analyze", methods=["POST"])
def analyze():
    if "user_id" not in session:
        return jsonify({"error": "unauthorized"}), 401

    text = request.json["text"]

    try:
        reply = text_model.generate_content(
            f"Give general health advice only.\n{text}"
        ).text
    except:
        reply = fallback_response(text)

    print("Saving history for user:", session["user_id"])

    con = get_db()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO chat_history(user_id, message, reply) VALUES (?, ?, ?)",
        (session["user_id"], text, reply)
    )
    con.commit()
    con.close()

    return jsonify({"reply": reply})

# ================= IMAGE ANALYSIS =================
@app.route("/analyze-image", methods=["POST"])
def analyze_image():
    if "user_id" not in session:
        return jsonify({"error": "unauthorized"}), 401

    img = request.files["image"]
    prompt = request.form.get("prompt", "")

    try:
        image = Image.open(io.BytesIO(img.read()))
        reply = vision_model.generate_content(
            ["Give general visible observations only.", image]
        ).text
    except:
        reply = fallback_response(prompt)

    con = get_db()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO chat_history(user_id, message, reply) VALUES (?, ?, ?)",
        (session["user_id"], "[Image] " + prompt, reply)
    )
    con.commit()
    con.close()

    return jsonify({"reply": reply})

# ================= CHAT HISTORY =================
@app.route("/history")
def history():
    if "user_id" not in session:
        return jsonify([])

    con = get_db()
    cur = con.cursor()
    cur.execute(
        "SELECT message, reply, timestamp FROM chat_history WHERE user_id=? ORDER BY timestamp DESC",
        (session["user_id"],)
    )
    rows = cur.fetchall()
    con.close()

    return jsonify([dict(r) for r in rows])

# ================= RUN =================
if __name__ == "__main__":
    app.run(debug=True)
