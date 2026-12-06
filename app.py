import os
import sqlite3
from datetime import datetime
from io import BytesIO

from flask import Flask, request, render_template_string, send_file, jsonify
from markupsafe import escape
from dotenv import load_dotenv
from google import genai

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


# CONFIGURATION

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

app = Flask(__name__)

DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "soilsense.db"
)

API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

ai_client = genai.Client(api_key=API_KEY) if API_KEY else None


# DATABASE

def create_database():

    conn = sqlite3.connect(DATABASE)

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


# CROP RECOMMENDATIONS

def recommend_crops(ph, moisture, soil_type, nitrogen, phosphorus, potassium):

    profiles = {
        "Wheat": {
            "ph": (6.0, 7.5),
            "moisture": (30, 60),
            "soils": ["Loamy", "Clay", "Silty"],
            "n": (40, 100),
            "p": (20, 60),
            "k": (30, 100)
        },

        "Rice": {
            "ph": (5.5, 7.0),
            "moisture": (50, 100),
            "soils": ["Clay", "Loamy", "Silty"],
            "n": (40, 100),
            "p": (20, 60),
            "k": (30, 100)
        },

        "Cotton": {
            "ph": (5.8, 8.0),
            "moisture": (30, 60),
            "soils": ["Loamy", "Silty"],
            "n": (40, 100),
            "p": (20, 60),
            "k": (40, 100)
        },

        "Maize": {
            "ph": (5.5, 7.5),
            "moisture": (35, 65),
            "soils": ["Loamy", "Silty"],
            "n": (50, 120),
            "p": (25, 70),
            "k": (35, 100)
        },

        "Sugarcane": {
            "ph": (6.0, 7.5),
            "moisture": (45, 80),
            "soils": ["Loamy", "Clay"],
            "n": (50, 120),
            "p": (25, 70),
            "k": (40, 120)
        },

        "Potato": {
            "ph": (5.0, 6.5),
            "moisture": (40, 70),
            "soils": ["Loamy", "Silty"],
            "n": (40, 100),
            "p": (25, 70),
            "k": (50, 120)
        }
    }

    recommendations = []

    for crop, profile in profiles.items():

        checks = [
            (ph, profile["ph"]),
            (moisture, profile["moisture"]),
            (nitrogen, profile["n"]),
            (phosphorus, profile["p"]),
            (potassium, profile["k"])
        ]

        score = sum(
            1 for value, limits in checks
            if limits[0] <= value <= limits[1]
        )

        if soil_type in profile["soils"]:
            score += 1

        recommendations.append({
            "name": crop,
            "score": score
        })

    return sorted(
        recommendations,
        key=lambda item: item["score"],
        reverse=True
    )


# GEMINI AI FUNCTION

def ask_ai(prompt, instructions, max_tokens=900):

    if not API_KEY or not ai_client:

        return (
            "Gemini AI is not configured. "
            "Please add GEMINI_API_KEY to your .env file."
        )

    try:

        response = ai_client.models.generate_content(
            model=MODEL,
            contents=(
                instructions.strip()
                + "\n\n"
                + prompt.strip()
            ),
            config={
                "max_output_tokens": max_tokens
            }
        )

        answer = response.text

        if not answer:
            return "Gemini did not return a response."

        return answer.strip()

    except Exception as error:

        print("Gemini API Error:", repr(error))

        return (
            "Gemini API request failed. "
            "Check your API key, internet connection "
            "and free-tier quota. See VS Code terminal "
            "for the exact error."
        )


# AI SOIL RECOMMENDATIONS

def generate_ai_recommendations(data, recommendations):

    crop_list = ", ".join(
        f"{item['name']} ({item['score']}/6)"
        for item in recommendations
    )

    prompt = f"""
    Analyze this farmer's manually entered soil information.

    Soil pH: {data['ph']}
    Moisture: {data['moisture']} percent
    Nitrogen: {data['nitrogen']}
    Phosphorus: {data['phosphorus']}
    Potassium: {data['potassium']}
    Soil type: {data['soil_type']}
    Current crop: {data['crop']}
    Land area: {data['area']} acres

    Existing crop scores:
    {crop_list}

    Give a report with these headings:

    1. Overall Soil Assessment
    2. Crop Suggestions
    3. Fertilizer Guidance
    4. Irrigation and Water Management
    5. Soil Improvement Suggestions
    6. Important Precautions

    Explain in simple language.
    """

    instructions = """
    You are SoilSense AI, an agricultural assistant
    for farmers in Pakistan.

    Use the provided soil values carefully.

    Important rules:
    - NPK measurement units are unknown.
    - Never invent fertilizer quantities or doses.
    - Never assume soil test units.
    - Explain that fertilizer decisions need verified
      laboratory units and local expert guidance.
    - Never guarantee crop yield.
    - Consider season, climate and irrigation.
    - Use understandable English.
    """

    return ask_ai(prompt, instructions, 1100)


# COMMON PAGE LAYOUT

def layout(title, content):

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">

    <head>

        <meta charset="UTF-8">

        <meta name="viewport"
              content="width=device-width, initial-scale=1">

        <title>{{ title }} | SoilSense Agent</title>

        <link rel="stylesheet"
        href="{{ url_for('static', filename='style.css') }}">

        <style>

            .ai-box {
                background: white;
                border: 1px solid #dce9df;
                border-radius: 14px;
                padding: 22px;
                margin: 25px 0;
            }

            .ai-box h2 {
                color: #14532d;
                margin-bottom: 12px;
            }

            .ai-answer {
                white-space: pre-wrap;
                line-height: 1.8;
                color: #263b2d;
            }

            .chat-box {
                position: fixed;
                right: 20px;
                bottom: 20px;
                width: 340px;
                max-width: calc(100% - 40px);
                background: white;
                border: 1px solid #dce9df;
                border-radius: 15px;
                padding: 15px;
                z-index: 9999;
                box-shadow: 0 5px 25px rgba(0,0,0,.15);
            }

            .chat-box h3 {
                color: #14532d;
                margin-bottom: 10px;
            }

            .chat-messages {
                height: 190px;
                overflow-y: auto;
                padding: 8px;
                background: #f4f8f4;
                border-radius: 8px;
                margin-bottom: 10px;
                font-size: 13px;
            }

            .chat-message {
                white-space: pre-wrap;
                margin-bottom: 10px;
                line-height: 1.5;
            }

            .chat-box input {
                width: 100%;
                padding: 11px;
                border: 1px solid #ccc;
                border-radius: 7px;
                margin-bottom: 8px;
            }

            .chat-box button {
                width: 100%;
                background: #15803d;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 11px;
                cursor: pointer;
            }

            .ai-label {
                display: inline-block;
                background: #dcfce7;
                color: #14532d;
                padding: 5px 10px;
                border-radius: 20px;
                font-size: 12px;
                margin-bottom: 12px;
            }

            @media(max-width: 500px) {
                .chat-box {
                    right: 10px;
                    bottom: 10px;
                    width: calc(100% - 20px);
                    max-width: none;
                }
            }

        </style>

    </head>

    <body>

        <header class="site-header">

            <div class="brand">

                <div class="brand-icon">🌱</div>

                <div>
                    <h1>SoilSense Agent</h1>
                    <p>Smart Soil Analysis & Farming Assistant</p>
                </div>

            </div>

            <nav>
                <a href="/">Dashboard</a>
                <a href="/history">Analysis History</a>
            </nav>

        </header>

        <main class="container">
            {{ content|safe }}
        </main>

        <footer>
            <strong>SoilSense Agent</strong>
            <p>Smart Agriculture System | Sensor-Free Soil Analysis</p>
        </footer>

        <div class="chat-box">

            <h3>🤖 SoilSense AI Assistant</h3>

            <div class="chat-messages" id="chatMessages">

                <div class="chat-message">
                    Hello! Ask me about soil, crops, fertilizer
                    or irrigation.
                </div>

            </div>

            <form id="chatForm">

                <input
                    type="text"
                    id="chatInput"
                    placeholder="Ask your farming question..."
                    maxlength="1000"
                    required
                >

                <button type="submit" id="chatButton">
                    Ask SoilSense AI
                </button>

            </form>

        </div>

        <script>

            const chatForm = document.getElementById("chatForm");
            const chatInput = document.getElementById("chatInput");
            const chatMessages = document.getElementById("chatMessages");
            const chatButton = document.getElementById("chatButton");

            function addMessage(label, message) {

                const div = document.createElement("div");

                div.className = "chat-message";
                div.textContent = label + ": " + message;

                chatMessages.appendChild(div);

                chatMessages.scrollTop =
                    chatMessages.scrollHeight;
            }

            chatForm.addEventListener("submit", async function(event) {

                event.preventDefault();

                const message = chatInput.value.trim();

                if (!message) return;

                addMessage("You", message);

                chatInput.value = "";

                chatButton.disabled = true;
                chatButton.textContent = "Thinking...";

                try {

                    const response = await fetch("/ask", {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            message: message
                        })
                    });

                    const result = await response.json();

                    if (!response.ok) {
                        throw new Error(
                            result.answer || "Request failed."
                        );
                    }

                    addMessage("SoilSense AI", result.answer);

                } catch(error) {

                    addMessage("Error", error.message);

                }

                chatButton.disabled = false;
                chatButton.textContent = "Ask SoilSense AI";

            });

        </script>

    </body>
    </html>

    """, title=title, content=content)


# DASHBOARD

@app.route("/")
def home():

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    stats = conn.execute("""
        SELECT COUNT(*) AS total,
               AVG(ph) AS avg_ph,
               SUM(area) AS total_area
        FROM soil_history
    """).fetchone()

    latest = conn.execute("""
        SELECT * FROM soil_history
        ORDER BY id DESC LIMIT 1
    """).fetchone()

    recent = conn.execute("""
        SELECT * FROM soil_history
        ORDER BY id DESC LIMIT 5
    """).fetchall()

    conn.close()

    total = stats["total"] or 0

    avg_ph = (
        round(stats["avg_ph"], 2)
        if stats["avg_ph"] is not None else 0
    )

    total_area = round(stats["total_area"] or 0, 2)

    latest_crop = escape(latest["crop"]) if latest else "No data"
    latest_status = escape(latest["soil_status"]) if latest else "No data"
    latest_date = escape(latest["date"]) if latest else "No analysis yet"

    if latest:
        n = latest["nitrogen"]
        p = latest["phosphorus"]
        k = latest["potassium"]
        moisture = latest["moisture"]
    else:
        n = p = k = moisture = 0

    def bar(value, maximum=100):
        return max(0, min(100, (value / maximum) * 100))

    recent_rows = ""

    for record in recent:

        recent_rows += f"""
        <tr>
            <td>{record['id']}</td>
            <td>{escape(record['date'])}</td>
            <td>{record['ph']}</td>
            <td>{escape(record['crop'])}</td>
            <td>{escape(record['soil_status'])}</td>
            <td>
                <a href="/download-report/{record['id']}">PDF</a>
            </td>
        </tr>
        """

    if not recent_rows:

        recent_rows = """
        <tr>
            <td colspan="6">
                No analysis records available yet.
            </td>
        </tr>
        """

    content = f"""
    <section class="hero">

        <div class="hero-content">

            <span class="eyebrow">
                SMART FARMING • SMART FUTURE
            </span>

            <h2>
                Understand Your Soil.<br>
                Grow Better Crops.
            </h2>

            <p>
                Enter your soil information and get useful insights
                about soil health, nutrients, water management and crops.
            </p>

            <a class="hero-button" href="#new-analysis">
                Start Soil Analysis →
            </a>

        </div>

        <div class="hero-image">

            <img
                src="https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1000&q=85"
                alt="Green agricultural field"
            >

        </div>

    </section>

    <section class="section-heading">

        <div>

            <span class="eyebrow">YOUR FARM AT A GLANCE</span>

            <h2>Dashboard Overview</h2>

            <p>
                Summary of your saved soil analysis records.
            </p>

        </div>

    </section>

    <section class="stats-grid">

        <div class="stat-card">
            <div class="stat-icon green">📊</div>
            <p>Total Analyses</p>
            <h3>{total}</h3>
            <span>Saved soil reports</span>
        </div>

        <div class="stat-card">
            <div class="stat-icon blue">🧪</div>
            <p>Average Soil pH</p>
            <h3>{avg_ph}</h3>
            <span>Across all analyses</span>
        </div>

        <div class="stat-card">
            <div class="stat-icon orange">🌾</div>
            <p>Total Land Analyzed</p>
            <h3>{total_area}</h3>
            <span>Acres of farmland</span>
        </div>

        <div class="stat-card">
            <div class="stat-icon purple">🌱</div>
            <p>Latest Crop</p>
            <h3 class="crop-name">{latest_crop}</h3>
            <span>Most recent entry</span>
        </div>

    </section>

    <section class="dashboard-grid">

        <div class="panel">

            <div class="panel-heading">

                <div>
                    <span class="eyebrow">LATEST RECORD</span>
                    <h2>Latest Soil Analysis</h2>
                </div>

                <span class="status-pill">{latest_status}</span>

            </div>

            <p class="muted">
                Analysis date: {latest_date}
            </p>

            <div class="nutrient-row">
                <div class="nutrient-label">
                    <strong>Nitrogen (N)</strong>
                    <span>{n}</span>
                </div>
                <div class="progress">
                    <div style="width:{bar(n, 120)}%"></div>
                </div>
            </div>

            <div class="nutrient-row">
                <div class="nutrient-label">
                    <strong>Phosphorus (P)</strong>
                    <span>{p}</span>
                </div>
                <div class="progress blue-progress">
                    <div style="width:{bar(p, 70)}%"></div>
                </div>
            </div>

            <div class="nutrient-row">
                <div class="nutrient-label">
                    <strong>Potassium (K)</strong>
                    <span>{k}</span>
                </div>
                <div class="progress orange-progress">
                    <div style="width:{bar(k, 120)}%"></div>
                </div>
            </div>

            <div class="nutrient-row">
                <div class="nutrient-label">
                    <strong>Moisture</strong>
                    <span>{moisture}%</span>
                </div>
                <div class="progress purple-progress">
                    <div style="width:{bar(moisture)}%"></div>
                </div>
            </div>

            <p class="chart-note">
                NPK units depend on the soil test used.
            </p>

        </div>

        <div class="panel quick-panel">

            <span class="eyebrow">QUICK ACTION</span>

            <h2>Ready to analyze your soil?</h2>

            <p>
                Add your soil pH, moisture and NPK values to receive
                crop suitability and AI soil management insights.
            </p>

            <a href="#new-analysis" class="primary-button">
                Start New Analysis
            </a>

            <a href="/history" class="secondary-button">
                View Analysis History
            </a>

        </div>

    </section>

    <section class="panel recent-panel">

        <div class="panel-heading">

            <div>
                <span class="eyebrow">YOUR RECORDS</span>
                <h2>Recent Soil Analyses</h2>
            </div>

            <a href="/history">View all →</a>

        </div>

        <div class="table-wrap">

            <table>

                <tr>
                    <th>ID</th>
                    <th>Date</th>
                    <th>pH</th>
                    <th>Crop</th>
                    <th>Soil Status</th>
                    <th>Report</th>
                </tr>

                {recent_rows}

            </table>

        </div>

    </section>

    <section class="panel form-panel" id="new-analysis">

        <span class="eyebrow">MANUAL SOIL DATA ENTRY</span>

        <h2>Start New Soil Analysis 🌱</h2>

        <p class="muted">
            Enter the values from your soil test.
            No physical sensor is required.
        </p>

        <form action="/analyze" method="POST">

            <div class="field">
                <label>Soil pH</label>
                <input type="number" step="0.1" min="0" max="14"
                       name="ph" placeholder="Example: 6.5" required>
            </div>

            <div class="field">
                <label>Moisture (%)</label>
                <input type="number" min="0" max="100"
                       name="moisture" placeholder="Example: 45" required>
            </div>

            <div class="field">
                <label>Nitrogen (N)</label>
                <input type="number" min="0" step="any"
                       name="nitrogen" placeholder="Enter nitrogen value" required>
            </div>

            <div class="field">
                <label>Phosphorus (P)</label>
                <input type="number" min="0" step="any"
                       name="phosphorus" placeholder="Enter phosphorus value" required>
            </div>

            <div class="field">
                <label>Potassium (K)</label>
                <input type="number" min="0" step="any"
                       name="potassium" placeholder="Enter potassium value" required>
            </div>

            <div class="field">
                <label>Soil Type</label>
                <select name="soil_type" required>
                    <option value="">Select soil type</option>
                    <option value="Clay">Clay</option>
                    <option value="Sand">Sand</option>
                    <option value="Loamy">Loamy</option>
                    <option value="Silty">Silty</option>
                </select>
            </div>

            <div class="field">
                <label>Current Crop</label>
                <input type="text" name="crop"
                       placeholder="Example: Wheat" required>
            </div>

            <div class="field">
                <label>Land Area (Acres)</label>
                <input type="number" step="0.1" min="0.1"
                       name="area" placeholder="Example: 5" required>
            </div>

            <button type="submit" class="submit-button">
                Analyze My Soil →
            </button>

        </form>

    </section>

    <p class="disclaimer">
        SoilSense provides educational estimates, not professional
        agronomic prescriptions. Actual farm decisions require verified
        soil-test units and local agricultural guidance.
    </p>
    """

    return layout("Dashboard", content)
# =========================
# PART 2: ANALYZE SOIL
# =========================

@app.route("/analyze", methods=["POST"])
def analyze():

    try:
        ph = float(request.form.get("ph", 0))
        moisture = float(request.form.get("moisture", 0))
        nitrogen = float(request.form.get("nitrogen", 0))
        phosphorus = float(request.form.get("phosphorus", 0))
        potassium = float(request.form.get("potassium", 0))

        soil_type = request.form.get("soil_type", "Unknown")
        crop = request.form.get("crop", "Unknown")
        area = request.form.get("area", "Not provided")

        if not 0 <= ph <= 14:
            return "Error: pH must be between 0 and 14."

        if not 0 <= moisture <= 100:
            return "Error: Moisture must be between 0 and 100."

        if min(nitrogen, phosphorus, potassium) < 0:
            return "Error: NPK values cannot be negative."

        # Soil pH status
        if ph < 5.5:
            ph_status = "Acidic Soil"
            ph_advice = "Soil is acidic. Consider a soil test before applying lime."
        elif ph <= 7.5:
            ph_status = "Suitable pH"
            ph_advice = "Soil pH is generally suitable for many crops."
        else:
            ph_status = "Alkaline Soil"
            ph_advice = "Soil is alkaline. Check nutrient availability through soil testing."

        # Moisture status
        if moisture < 30:
            moisture_status = "Low Moisture"
            moisture_advice = "Soil moisture is low. Irrigation may be needed."
        elif moisture <= 70:
            moisture_status = "Moderate Moisture"
            moisture_advice = "Moisture level is moderate. Monitor the crop regularly."
        else:
            moisture_status = "High Moisture"
            moisture_advice = "Moisture is high. Check drainage to avoid waterlogging."

        # NPK status
        npk_advice = []

        if nitrogen < 40:
            npk_advice.append("Nitrogen appears low. Verify with a soil test.")
        else:
            npk_advice.append("Nitrogen level is relatively higher.")

        if phosphorus < 20:
            npk_advice.append("Phosphorus appears low. Verify before applying fertilizer.")
        else:
            npk_advice.append("Phosphorus level is relatively higher.")

        if potassium < 30:
            npk_advice.append("Potassium appears low. Verify before applying fertilizer.")
        else:
            npk_advice.append("Potassium level is relatively higher.")

        # Crop recommendation
        crop_result = get_crop_recommendations(
            ph, moisture, nitrogen, phosphorus, potassium
        )

        # Overall status
        if ph_status == "Suitable pH" and moisture_status == "Moderate Moisture":
            soil_status = "Good"
        else:
            soil_status = "Needs Attention"

        # Save record in database
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO soil_history
            (date, ph, moisture, nitrogen, phosphorus, potassium,
             soil_type, crop, area, soil_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ph,
            moisture,
            nitrogen,
            phosphorus,
            potassium,
            soil_type,
            crop,
            area,
            soil_status
        ))

        report_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # AI recommendations
        soil_information = f"""
        Soil pH: {ph}
        Moisture: {moisture}%
        Nitrogen: {nitrogen}
        Phosphorus: {phosphorus}
        Potassium: {potassium}
        Soil Type: {soil_type}
        Selected Crop: {crop}
        Area: {area}

        pH Status: {ph_status}
        Moisture Status: {moisture_status}
        """

        ai_result = generate_ai_recommendations(soil_information)

        content = f"""
        <div class="container">
            <h2>Soil Analysis Report</h2>

            <div class="card">
                <h3>Soil Information</h3>
                <p><b>pH:</b> {ph}</p>
                <p><b>Moisture:</b> {moisture}%</p>
                <p><b>Nitrogen:</b> {nitrogen}</p>
                <p><b>Phosphorus:</b> {phosphorus}</p>
                <p><b>Potassium:</b> {potassium}</p>
                <p><b>Soil Type:</b> {escape(soil_type)}</p>
                <p><b>Crop:</b> {escape(crop)}</p>
                <p><b>Area:</b> {escape(area)}</p>
            </div>

            <div class="card">
                <h3>Analysis Results</h3>
                <p><b>Overall Status:</b> {soil_status}</p>
                <p><b>pH Status:</b> {ph_status}</p>
                <p>{ph_advice}</p>
                <p><b>Moisture Status:</b> {moisture_status}</p>
                <p>{moisture_advice}</p>
            </div>

            <div class="card">
                <h3>NPK Analysis</h3>
                <ul>
                    {''.join(f'<li>{escape(item)}</li>' for item in npk_advice)}
                </ul>
            </div>

            <div class="card">
                <h3>Crop Recommendations</h3>
                <p>{escape(str(crop_result))}</p>
            </div>

            <div class="card">
                <h3>AI Recommendations</h3>
                <p style="white-space: pre-wrap;">{escape(ai_result)}</p>
            </div>

            <a class="btn" href="/download-report/{report_id}">
                Download PDF Report
            </a>

            <a class="btn" href="/">New Soil Analysis</a>
        </div>
        """

        return layout("Soil Analysis", content)

    except ValueError:
        return "Please enter valid numeric values for soil data."

    except Exception as e:
        return f"Analysis Error: {escape(str(e))}"


# =========================
# PART 2: HISTORY PAGE
# =========================

@app.route("/history")
def history():

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    records = conn.execute("""
        SELECT * FROM soil_history
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    rows = ""

    for record in records:
        rows += f"""
        <tr>
            <td>{record['id']}</td>
            <td>{escape(str(record['date']))}</td>
            <td>{record['ph']}</td>
            <td>{record['moisture']}%</td>
            <td>{record['nitrogen']}</td>
            <td>{record['phosphorus']}</td>
            <td>{record['potassium']}</td>
            <td>{escape(str(record['crop']))}</td>
            <td>{escape(str(record['soil_status']))}</td>
            <td>
                <a href="/download-report/{record['id']}">PDF</a>
            </td>
        </tr>
        """

    if not rows:
        rows = """
        <tr>
            <td colspan="10">No soil analysis records found.</td>
        </tr>
        """

    content = f"""
    <div class="container">
        <h2>Soil Analysis History</h2>

        <div class="card" style="overflow-x:auto;">
            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>Date</th>
                        <th>pH</th>
                        <th>Moisture</th>
                        <th>N</th>
                        <th>P</th>
                        <th>K</th>
                        <th>Crop</th>
                        <th>Status</th>
                        <th>Report</th>
                    </tr>
                </thead>
                <tbody>
                    {rows}
                </tbody>
            </table>
        </div>
    </div>
    """

    return layout("History", content)


# =========================
# PART 2: PDF REPORT
# =========================

@app.route("/download-report/<int:report_id>")
def download_report(report_id):

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    record = conn.execute("""
        SELECT * FROM soil_history WHERE id = ?
    """, (report_id,)).fetchone()

    conn.close()

    if record is None:
        return "Report not found.", 404

    pdf_buffer = BytesIO()

    pdf = canvas.Canvas(pdf_buffer, pagesize=A4)
    width, height = A4

    y = height - 60

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(50, y, "SoilSense AI Report")

    y -= 40

    pdf.setFont("Helvetica", 11)

    report_data = [
        ("Report ID", record["id"]),
        ("Date", record["date"]),
        ("pH", record["ph"]),
        ("Moisture", str(record["moisture"]) + "%"),
        ("Nitrogen", record["nitrogen"]),
        ("Phosphorus", record["phosphorus"]),
        ("Potassium", record["potassium"]),
        ("Soil Type", record["soil_type"]),
        ("Crop", record["crop"]),
        ("Area", record["area"]),
        ("Soil Status", record["soil_status"])
    ]

    for label, value in report_data:

        if y < 60:
            pdf.showPage()
            y = height - 60
            pdf.setFont("Helvetica", 11)

        pdf.drawString(50, y, f"{label}: {value}")
        y -= 25

    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(
        50,
        40,
        "SoilSense AI - This report is for informational purposes."
    )

    pdf.save()

    pdf_buffer.seek(0)

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"SoilSense_Report_{report_id}.pdf",
        mimetype="application/pdf"
    )
# =========================
# PART 3: AI CHATBOT
# =========================

@app.route("/ask", methods=["POST"])
def ask():

    try:
        data = request.get_json(silent=True) or {}
        message = data.get("message", "").strip()

        if not message:
            return jsonify({
                "answer": "Please enter your question."
            })

        instructions = """
        You are SoilSense AI, an agricultural assistant.

        Help farmers understand:
        - Soil pH
        - Soil moisture
        - Nitrogen, phosphorus and potassium
        - Soil types
        - Crop selection
        - Fertilizer and irrigation guidance

        Give simple and practical answers.
        Do not invent soil test results.
        Always recommend laboratory soil testing before
        making exact fertilizer application decisions.
        """

        answer = ask_ai(
            instructions,
            message,
            max_tokens=500
        )

        return jsonify({
            "answer": answer
        })

    except Exception as e:
        return jsonify({
            "answer": "Chatbot error: " + str(e)
        }), 500


# =========================
# PART 3: FINAL APPLICATION
# =========================

if __name__ == "__main__":
    create_database()

    print("================================")
    print("       SoilSense AI Started")
    print("================================")
    print("Open: http://127.0.0.1:5000")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )