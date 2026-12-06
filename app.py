
import os
import sqlite3
from datetime import datetime
from io import BytesIO

from flask import Flask, request, render_template, render_template_string, send_file, jsonify
from dotenv import load_dotenv
from google import genai
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "soilsense.db")

load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "soilsense-local-key")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

ai_client = None
if GEMINI_API_KEY:
    try:
        ai_client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception as error:
        print("Gemini initialization error:", error)


def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_database():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS soil_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            ph REAL,
            moisture REAL,
            nitrogen REAL,
            phosphorus REAL,
            potassium REAL,
            soil_type TEXT,
            crop TEXT,
            area REAL,
            soil_status TEXT
        )
    """)
    conn.commit()
    conn.close()


create_database()


def ask_ai(prompt):
    if not ai_client:
        return "Gemini AI is not configured. Check GEMINI_API_KEY in your .env file."

    try:
        response = ai_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )
        return getattr(response, "text", None) or "AI could not generate a response."
    except Exception as error:
        print("Gemini API error:", error)
        return "AI service is temporarily unavailable. Check your API key, model name, and internet connection."


def generate_ai_recommendations(data):
    prompt = f"""
You are SoilSense AI, an agricultural soil analysis assistant.

Manually entered soil information:
pH: {data['ph']}
Moisture: {data['moisture']}%
Nitrogen: {data['nitrogen']}
Phosphorus: {data['phosphorus']}
Potassium: {data['potassium']}
Soil type: {data['soil_type']}
Current crop: {data['crop']}
Land area: {data['area']} acres

Explain the soil condition, nutrient observations, general fertilizer
options, crop improvement advice, and practical next steps.
Use simple English. Do not invent laboratory results.
Mention that fertilizer quantities should be confirmed through
a proper soil test and local agricultural expert.
"""
    return ask_ai(prompt)


def analyze_soil(ph, moisture, nitrogen, phosphorus, potassium):
    if ph < 5.5:
        ph_status = "Acidic"
        ph_advice = "Soil is acidic. Lime may be needed after soil testing."
    elif ph <= 7.5:
        ph_status = "Neutral"
        ph_advice = "Soil pH is in a generally suitable range."
    else:
        ph_status = "Alkaline"
        ph_advice = "Soil is alkaline. Gypsum may help in some sodic soils; confirm with testing."

    if moisture < 30:
        moisture_status = "Low"
        moisture_advice = "Moisture is low. Improve irrigation and organic matter."
    elif moisture <= 60:
        moisture_status = "Moderate"
        moisture_advice = "Moisture is in a moderate range."
    else:
        moisture_status = "High"
        moisture_advice = "Moisture is high. Check drainage to avoid waterlogging."

    nutrients = []

    for name, value, threshold, fertilizer in [
        ("Nitrogen", nitrogen, 50, "Urea"),
        ("Phosphorus", phosphorus, 25, "DAP"),
        ("Potassium", potassium, 50, "SOP or MOP")
    ]:
        low = value < threshold
        nutrients.append({
            "name": name,
            "value": value,
            "status": "Low" if low else "Good",
            "advice": (
                f"{name} may be low. {fertilizer} is a common fertilizer option."
                if low else f"{name} is above the demo threshold."
            )
        })

    low_count = sum(1 for item in nutrients if item["status"] == "Low")

    if low_count >= 2 or ph_status in ("Acidic", "Alkaline"):
        overall_status = "Needs Improvement"
    elif low_count == 1 or moisture_status != "Moderate":
        overall_status = "Moderate Condition"
    else:
        overall_status = "Good Condition"

    return {
        "ph_status": ph_status,
        "ph_advice": ph_advice,
        "moisture_status": moisture_status,
        "moisture_advice": moisture_advice,
        "nutrients": nutrients,
        "overall_status": overall_status
    }


CROP_PROFILES = {
    "Wheat": {"ph": (5.5, 7.5), "moisture": (30, 60)},
    "Rice": {"ph": (5.5, 7.0), "moisture": (50, 80)},
    "Cotton": {"ph": (5.8, 8.0), "moisture": (25, 55)},
    "Maize": {"ph": (5.5, 7.5), "moisture": (35, 65)},
    "Sugarcane": {"ph": (6.0, 7.5), "moisture": (40, 70)},
    "Potato": {"ph": (5.0, 6.5), "moisture": (35, 65)}
}


def crop_recommendations(ph, moisture):
    results = []

    for crop, profile in CROP_PROFILES.items():
        score = 0
        if profile["ph"][0] <= ph <= profile["ph"][1]:
            score += 3
        if profile["moisture"][0] <= moisture <= profile["moisture"][1]:
            score += 3

        results.append({
            "crop": crop,
            "score": score,
            "percentage": round(score / 6 * 100)
        })

    return sorted(results, key=lambda item: item["score"], reverse=True)


def layout(title, content):
    page = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{{ title }}</title>
        <link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
    </head>
    <body>
        <header class="site-header">
            <div class="header-inner">
                <a class="brand" href="/">🌱 SoilSense <span>AI</span></a>
                <nav>
                    <a href="/">Dashboard</a>
                    <a href="/history">History</a>
                </nav>
            </div>
        </header>

        <main class="page-content">{{ content|safe }}</main>

        <button class="chat-toggle" id="chatToggle" aria-label="Open AI assistant">✦</button>

        <section class="chat-widget" id="chatWidget">
            <div class="chat-heading">
                <div><strong>SoilSense AI</strong><small>Your farming assistant</small></div>
                <button id="chatClose" aria-label="Close chat">×</button>
            </div>
            <div class="chat-messages" id="chatMessages">
                <div class="bot-message">Hello! Ask me anything about soil, pH, nutrients, crops, or fertilizers.</div>
            </div>
            <form id="chatForm" class="chat-form">
                <input id="chatInput" type="text" placeholder="Ask about your soil..." autocomplete="off">
                <button type="submit">Send</button>
            </form>
        </section>

        <script>
        const toggle = document.getElementById("chatToggle");
        const widget = document.getElementById("chatWidget");
        const close = document.getElementById("chatClose");
        const form = document.getElementById("chatForm");
        const input = document.getElementById("chatInput");
        const messages = document.getElementById("chatMessages");

        toggle.addEventListener("click", () => {
            widget.classList.add("chat-open");
            toggle.classList.add("chat-hidden");
            input.focus();
        });

        close.addEventListener("click", () => {
            widget.classList.remove("chat-open");
            toggle.classList.remove("chat-hidden");
        });

        form.addEventListener("submit", async (event) => {
            event.preventDefault();
            const message = input.value.trim();
            if (!message) return;

            const userBubble = document.createElement("div");
            userBubble.className = "user-message";
            userBubble.textContent = message;
            messages.appendChild(userBubble);
            input.value = "";

            const loading = document.createElement("div");
            loading.className = "bot-message";
            loading.textContent = "Thinking...";
            messages.appendChild(loading);
            messages.scrollTop = messages.scrollHeight;

            try {
                const response = await fetch("/ask", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({message})
                });
                const data = await response.json();
                loading.textContent = data.reply || "No response received.";
            } catch (error) {
                loading.textContent = "Could not connect. Please try again.";
            }

            messages.scrollTop = messages.scrollHeight;
        });
        </script>
    </body>
    </html>
    """
    return render_template_string(page, title=title, content=content)


@app.route("/")
def index():
    conn = get_connection()

    total = conn.execute("SELECT COUNT(*) FROM soil_history").fetchone()[0]
    average = conn.execute("SELECT AVG(ph) FROM soil_history").fetchone()[0]
    land = conn.execute("SELECT SUM(area) FROM soil_history").fetchone()[0]
    latest = conn.execute(
        "SELECT * FROM soil_history ORDER BY id DESC LIMIT 1"
    ).fetchone()
    recent = conn.execute(
        "SELECT * FROM soil_history ORDER BY id DESC LIMIT 5"
    ).fetchall()

    conn.close()

    stats = {
        "total": total,
        "average": round(average, 2) if average is not None else 0,
        "land": round(land, 2) if land is not None else 0,
        "latest": latest,
        "recent": recent
    }

    content = render_template("index.html", stats=stats)
    return layout("SoilSense AI Dashboard", content)


@app.route("/analyze", methods=["POST"])
def analyze():
    try:
        ph = float(request.form.get("ph", 0))
        moisture = float(request.form.get("moisture", 0))
        nitrogen = float(request.form.get("nitrogen", 0))
        phosphorus = float(request.form.get("phosphorus", 0))
        potassium = float(request.form.get("potassium", 0))
        area = float(request.form.get("area", 0))

        soil_type = request.form.get("soil_type", "Loamy")
        crop = request.form.get("crop", "Wheat")

        if not 0 <= ph <= 14:
            return "pH must be between 0 and 14.", 400
        if not 0 <= moisture <= 100:
            return "Moisture must be between 0 and 100.", 400
        if min(nitrogen, phosphorus, potassium, area) < 0:
            return "Values cannot be negative.", 400
        if soil_type not in ["Clay", "Sand", "Loamy", "Silty"]:
            return "Invalid soil type.", 400
        if crop not in CROP_PROFILES:
            return "Invalid crop.", 400

        data = {
            "ph": ph,
            "moisture": moisture,
            "nitrogen": nitrogen,
            "phosphorus": phosphorus,
            "potassium": potassium,
            "soil_type": soil_type,
            "crop": crop,
            "area": area
        }

        analysis = analyze_soil(ph, moisture, nitrogen, phosphorus, potassium)
        crops = crop_recommendations(ph, moisture)

        conn = get_connection()
        cursor = conn.execute("""
            INSERT INTO soil_history (
                date, ph, moisture, nitrogen, phosphorus, potassium,
                soil_type, crop, area, soil_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ph, moisture, nitrogen, phosphorus, potassium,
            soil_type, crop, area, analysis["overall_status"]
        ))

        record_id = cursor.lastrowid
        conn.commit()
        conn.close()

        ai_recommendation = generate_ai_recommendations(data)

        result = {
            "id": record_id,
            "date": datetime.now().strftime("%d %B %Y, %I:%M %p"),
            **data,
            **analysis,
            "crops": crops,
            "ai_recommendation": ai_recommendation
        }

        content = render_template("result.html", result=result)
        return layout("Soil Analysis Result", content)

    except ValueError:
        return "Please enter valid numeric values.", 400
    except Exception as error:
        print("Analysis error:", error)
        return "An unexpected error occurred during analysis.", 500


@app.route("/history")
def history():
    conn = get_connection()
    records = conn.execute(
        "SELECT * FROM soil_history ORDER BY id DESC"
    ).fetchall()
    conn.close()

    content = render_template_string("""
    <section class="page-heading">
        <span class="eyebrow">YOUR RECORDS</span>
        <h1>Soil Analysis History</h1>
        <p>Review your previous soil analysis records.</p>
    </section>
    <section class="panel">
        <div class="table-wrap">
        <table>
            <thead><tr>
                <th>ID</th><th>Date</th><th>pH</th><th>Moisture</th>
                <th>Crop</th><th>Soil Type</th><th>Status</th><th>Report</th>
            </tr></thead>
            <tbody>
            {% for r in records %}
            <tr>
                <td>#{{ r.id }}</td>
                <td>{{ r.date }}</td>
                <td>{{ r.ph }}</td>
                <td>{{ r.moisture }}%</td>
                <td>{{ r.crop }}</td>
                <td>{{ r.soil_type }}</td>
                <td><span class="status-pill">{{ r.soil_status }}</span></td>
                <td><a class="text-link" href="/download-report/{{ r.id }}">PDF</a></td>
            </tr>
            {% else %}
            <tr><td colspan="8">No analysis records found.</td></tr>
            {% endfor %}
            </tbody>
        </table>
        </div>
    </section>
    """, records=records)

    return layout("Analysis History", content)


@app.route("/download-report/<int:record_id>")
def download_report(record_id):
    conn = get_connection()
    record = conn.execute(
        "SELECT * FROM soil_history WHERE id = ?", (record_id,)
    ).fetchone()
    conn.close()

    if not record:
        return "Report not found.", 404

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 60

    pdf.setTitle("SoilSense Soil Analysis Report")
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(50, y, "SoilSense AI")
    y -= 28

    pdf.setFont("Helvetica", 12)
    pdf.drawString(50, y, "Soil Analysis Report")
    y -= 40

    fields = [
        ("Report ID", record["id"]),
        ("Date", record["date"]),
        ("pH", record["ph"]),
        ("Moisture", str(record["moisture"]) + "%"),
        ("Nitrogen", record["nitrogen"]),
        ("Phosphorus", record["phosphorus"]),
        ("Potassium", record["potassium"]),
        ("Soil Type", record["soil_type"]),
        ("Current Crop", record["crop"]),
        ("Land Area", str(record["area"]) + " Acres"),
        ("Overall Status", record["soil_status"])
    ]

    pdf.setFont("Helvetica", 11)
    for label, value in fields:
        pdf.drawString(55, y, f"{label}: {value}")
        y -= 23

    y -= 15
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(50, y, "Important Note")
    y -= 20
    pdf.setFont("Helvetica", 9)
    pdf.drawString(50, y, "This report uses manually entered information.")
    y -= 15
    pdf.drawString(50, y, "It is not a replacement for a certified laboratory soil test.")

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"SoilSense_Report_{record_id}.pdf",
        mimetype="application/pdf"
    )


@app.route("/ask", methods=["POST"])
def ask():
    body = request.get_json(silent=True) or {}
    message = str(body.get("message", "")).strip()

    if not message:
        return jsonify({"reply": "Please enter a message."}), 400
    if len(message) > 2000:
        return jsonify({"reply": "Please keep your message under 2000 characters."}), 400

    prompt = f"""
You are SoilSense AI, a helpful agricultural assistant.
Answer in simple language about soil, pH, moisture, nutrients,
fertilizers, crops, and farming.
Do not claim to have measured soil yourself.
Do not invent laboratory results or unsupported fertilizer quantities.

User question: {message}
"""
    return jsonify({"reply": ask_ai(prompt)})


if __name__ == "__main__":
    print("================================")
    print("       SoilSense AI Started")
    print("================================")
    print("Open: http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=True)
