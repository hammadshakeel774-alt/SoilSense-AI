import os
import sqlite3
from datetime import datetime
from io import BytesIO

from flask import (
    Flask, request, render_template, render_template_string,
    send_file, jsonify, session, redirect, url_for
)
from dotenv import load_dotenv
from google import genai

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ==========================================
# BASIC CONFIGURATION
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "soilsense.db")

load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "soilsense-local-key")
app.config["SESSION_PERMANENT"] = False

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

ai_client = None

if GEMINI_API_KEY:
    try:
        ai_client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception as error:
        print("Gemini initialization error:", error)


# ==========================================
# LANGUAGE TRANSLATIONS
# ==========================================

TRANSLATIONS = {
    "English": {
        "dashboard": "Dashboard",
        "history": "History",
        "language": "Language",
        "hero_eyebrow": "SMART AGRICULTURE • SOIL INTELLIGENCE",
        "hero_title": "Understand your soil.",
        "hero_title_second": "Grow a better future.",
        "hero_description": "Analyze soil conditions, explore nutrient insights, and get practical crop guidance with SoilSense AI.",
        "start_analysis": "Start Soil Analysis",
        "total_analyses": "Total Analyses",
        "saved_records": "Saved soil records",
        "average_ph": "Average pH",
        "across_records": "Across your records",
        "total_land": "Total Land",
        "acres": "Acres",
        "recorded_area": "Recorded land area",
        "manual_entry": "MANUAL DATA ENTRY",
        "analyze_soil": "Analyze Your Soil",
        "enter_information": "Enter your soil information to generate an analysis.",
        "sensor_free": "Sensor-Free Analysis",
        "soil_measurements": "Soil Measurements",
        "enter_values": "Enter the available soil values.",
        "ph": "Soil pH",
        "moisture": "Moisture (%)",
        "nitrogen": "Nitrogen (N)",
        "phosphorus": "Phosphorus (P)",
        "potassium": "Potassium (K)",
        "soil_type": "Soil Type",
        "valid_ph": "Valid range: 0–14",
        "valid_moisture": "Enter percentage from 0 to 100",
        "test_value": "Enter your available test value",
        "select_soil": "Select your soil category",
        "loamy": "Loamy",
        "clay": "Clay",
        "sandy": "Sandy",
        "silty": "Silty",
        "crop_land": "Crop & Land Information",
        "current_crop": "Current Crop",
        "land_area": "Land Area (Acres)",
        "tell_crop": "Tell us what you are currently growing.",
        "ready": "Ready to analyze?",
        "report_generated": "Your report will be generated after submission.",
        "analyze_button": "Analyze My Soil",
        "activity": "YOUR ACTIVITY",
        "recent_analyses": "Recent Analyses",
        "latest_reports": "Your latest saved soil reports.",
        "view_history": "View all history",
        "date": "Date",
        "crop": "Crop",
        "status": "Status",
        "report": "Report",
        "pdf": "PDF",
        "no_analyses": "No analyses yet. Submit your first soil analysis above.",
        "footer": "Sensor-Free Soil Analysis • Smarter Farming Decisions",
        "result_title": "Your Soil Analysis",
        "completed_on": "Analysis completed on",
        "overall_condition": "OVERALL SOIL CONDITION",
        "report_ready": "Your soil report is ready. Review the observations and recommendations below.",
        "soil_overview": "SOIL OVERVIEW",
        "measurement_results": "Measurement Results",
        "manual_values": "Your manually entered soil values.",
        "crop_soil": "soil",
        "recorded_area_text": "Recorded land area",
        "nutrient_insights": "NUTRIENT INSIGHTS",
        "npk_analysis": "NPK Analysis",
        "nutrient_description": "Review nutrient levels and general fertilizer options.",
        "crop_matching": "CROP MATCHING",
        "crop_suggestions": "Crop Suitability Suggestions",
        "crop_description": "Indicative matching based on pH and moisture only.",
        "match": "match",
        "ai_guidance": "AI-POWERED GUIDANCE",
        "gemini_recommendations": "Gemini AI Recommendations",
        "additional_guidance": "Additional guidance based on the values you entered.",
        "ai_assistant": "SoilSense AI Assistant",
        "ai_generated": "AI-generated agricultural guidance",
        "important": "Important:",
        "disclaimer": "These results are indicative and depend on manually entered values. The nutrient thresholds and crop matching are demonstration rules, not certified laboratory measurements. Confirm fertilizer selection and quantities through a proper soil test and local agricultural expert.",
        "download_pdf": "Download PDF Report",
        "new_analysis": "New Soil Analysis",
        "history_title": "Soil Analysis History",
        "your_records": "YOUR RECORDS",
        "previous_records": "Review your previous soil analysis records.",
        "id": "ID",
        "no_records": "No analysis records found.",
        "chat_title": "Your farming assistant",
        "chat_welcome": "Hello! Ask me anything about soil, pH, nutrients, crops, or fertilizers.",
        "chat_placeholder": "Ask about your soil...",
        "send": "Send",
        "thinking": "Thinking...",
        "chat_error": "Could not connect. Please try again.",
        "empty_message": "Please enter a message.",
        "long_message": "Please keep your message under 2000 characters.",
        "acidic": "Acidic",
        "neutral": "Neutral",
        "alkaline": "Alkaline",
        "low": "Low",
        "moderate": "Moderate",
        "high": "High",
        "good": "Good",
        "needs_improvement": "Needs Improvement",
        "moderate_condition": "Moderate Condition",
        "good_condition": "Good Condition",
        "invalid_ph": "pH must be between 0 and 14.",
        "invalid_moisture": "Moisture must be between 0 and 100.",
        "negative_values": "Values cannot be negative.",
        "invalid_soil": "Invalid soil type.",
        "invalid_crop": "Invalid crop.",
        "valid_numbers": "Please enter valid numeric values.",
        "unexpected_error": "An unexpected error occurred during analysis.",
        "report_not_found": "Report not found.",
        "report_title": "Soil Analysis Report",
        "report_id": "Report ID",
        "overall_status": "Overall Status",
        "important_note": "Important Note",
        "manual_report": "This report uses manually entered information.",
        "lab_note": "It is not a replacement for a certified laboratory soil test.",
        "wheat": "Wheat",
        "rice": "Rice",
        "cotton": "Cotton",
        "maize": "Maize",
        "sugarcane": "Sugarcane",
        "potato": "Potato",
        "nitrogen_low": "Nitrogen may be low. Urea is a common fertilizer option.",
        "phosphorus_low": "Phosphorus may be low. DAP is a common fertilizer option.",
        "potassium_low": "Potassium may be low. SOP or MOP is a common fertilizer option.",
        "nitrogen_good": "Nitrogen is above the demo threshold.",
        "phosphorus_good": "Phosphorus is above the demo threshold.",
        "potassium_good": "Potassium is above the demo threshold.",
        "ph_acid_advice": "Soil is acidic. Lime may be needed after soil testing.",
        "ph_neutral_advice": "Soil pH is in a generally suitable range.",
        "ph_alkaline_advice": "Soil is alkaline. Gypsum may help in some sodic soils; confirm with testing.",
        "moisture_low_advice": "Moisture is low. Improve irrigation and organic matter.",
        "moisture_moderate_advice": "Moisture is in a moderate range.",
        "moisture_high_advice": "Moisture is high. Check drainage to avoid waterlogging."
    },

    "Urdu": {
        "dashboard": "ڈیش بورڈ",
        "history": "تاریخ",
        "language": "زبان",
        "hero_eyebrow": "جدید زراعت • مٹی کی ذہین جانچ",
        "hero_title": "اپنی مٹی کو سمجھیں۔",
        "hero_title_second": "بہتر مستقبل اگائیں۔",
        "hero_description": "SoilSense AI کے ذریعے مٹی کی حالت، غذائی اجزاء اور فصلوں کے لیے مفید رہنمائی حاصل کریں۔",
        "start_analysis": "مٹی کا تجزیہ شروع کریں",
        "total_analyses": "کل تجزیے",
        "saved_records": "محفوظ شدہ مٹی کے ریکارڈ",
        "average_ph": "اوسط پی ایچ",
        "across_records": "تمام ریکارڈ کا اوسط",
        "total_land": "کل زمین",
        "acres": "ایکڑ",
        "recorded_area": "ریکارڈ شدہ زمین",
        "manual_entry": "دستی معلومات کا اندراج",
        "analyze_soil": "اپنی مٹی کا تجزیہ کریں",
        "enter_information": "تجزیہ حاصل کرنے کے لیے اپنی مٹی کی معلومات درج کریں۔",
        "sensor_free": "بغیر سینسر کے تجزیہ",
        "soil_measurements": "مٹی کی پیمائش",
        "enter_values": "مٹی کی دستیاب قدریں درج کریں۔",
        "ph": "مٹی کا پی ایچ",
        "moisture": "نمی (%)",
        "nitrogen": "نائٹروجن (N)",
        "phosphorus": "فاسفورس (P)",
        "potassium": "پوٹاشیم (K)",
        "soil_type": "مٹی کی قسم",
        "valid_ph": "درست حد: 0 سے 14",
        "valid_moisture": "0 سے 100 تک فیصد درج کریں",
        "test_value": "دستیاب ٹیسٹ کی قدر درج کریں",
        "select_soil": "مٹی کی قسم منتخب کریں",
        "loamy": "زرخیز بھربھری مٹی",
        "clay": "چکنی مٹی",
        "sandy": "ریتلی مٹی",
        "silty": "گاد والی مٹی",
        "crop_land": "فصل اور زمین کی معلومات",
        "current_crop": "موجودہ فصل",
        "land_area": "زمین کا رقبہ (ایکڑ)",
        "tell_crop": "بتائیں کہ آپ اس وقت کون سی فصل اگا رہے ہیں۔",
        "ready": "کیا آپ تجزیے کے لیے تیار ہیں؟",
        "report_generated": "جمع کروانے کے بعد آپ کی رپورٹ تیار ہو جائے گی۔",
        "analyze_button": "میری مٹی کا تجزیہ کریں",
        "activity": "آپ کی سرگرمیاں",
        "recent_analyses": "حالیہ تجزیے",
        "latest_reports": "آپ کی تازہ ترین محفوظ شدہ رپورٹس۔",
        "view_history": "تمام سابقہ ریکارڈ دیکھیں",
        "date": "تاریخ",
        "crop": "فصل",
        "status": "حالت",
        "report": "رپورٹ",
        "pdf": "پی ڈی ایف",
        "no_analyses": "ابھی کوئی تجزیہ موجود نہیں۔ اپنا پہلا تجزیہ جمع کروائیں۔",
        "footer": "بغیر سینسر مٹی کا تجزیہ • بہتر زرعی فیصلے",
        "result_title": "آپ کی مٹی کا تجزیہ",
        "completed_on": "تجزیہ مکمل ہونے کی تاریخ",
        "overall_condition": "مٹی کی مجموعی حالت",
        "report_ready": "آپ کی مٹی کی رپورٹ تیار ہے۔ نیچے دی گئی معلومات اور تجاویز کا جائزہ لیں۔",
        "soil_overview": "مٹی کا جائزہ",
        "measurement_results": "پیمائش کے نتائج",
        "manual_values": "آپ کی درج کردہ مٹی کی قدریں۔",
        "crop_soil": "مٹی",
        "recorded_area_text": "ریکارڈ شدہ زمین کا رقبہ",
        "nutrient_insights": "غذائی اجزاء کی معلومات",
        "npk_analysis": "این پی کے تجزیہ",
        "nutrient_description": "غذائی اجزاء کی سطح اور عمومی کھاد کے اختیارات دیکھیں۔",
        "crop_matching": "فصلوں کا انتخاب",
        "crop_suggestions": "موزوں فصلوں کی تجاویز",
        "crop_description": "صرف پی ایچ اور نمی کی بنیاد پر ابتدائی مطابقت۔",
        "match": "مطابقت",
        "ai_guidance": "مصنوعی ذہانت کی رہنمائی",
        "gemini_recommendations": "جیمنی اے آئی کی تجاویز",
        "additional_guidance": "آپ کی درج کردہ معلومات کی بنیاد پر اضافی رہنمائی۔",
        "ai_assistant": "سوائل سینس اے آئی معاون",
        "ai_generated": "مصنوعی ذہانت کی زرعی رہنمائی",
        "important": "اہم نوٹ:",
        "disclaimer": "یہ نتائج درج کردہ معلومات پر مبنی ابتدائی اندازے ہیں۔ غذائی اجزاء کی حدیں اور فصلوں کی مطابقت صرف نمائشی اصولوں پر مبنی ہیں، یہ تصدیق شدہ لیبارٹری نتائج نہیں ہیں۔ کھاد اور اس کی مقدار کا فیصلہ مستند مٹی کے ٹیسٹ اور مقامی زرعی ماہر کے مشورے سے کریں۔",
        "download_pdf": "پی ڈی ایف رپورٹ ڈاؤن لوڈ کریں",
        "new_analysis": "نیا مٹی کا تجزیہ",
        "history_title": "مٹی کے تجزیوں کی تاریخ",
        "your_records": "آپ کے ریکارڈ",
        "previous_records": "اپنے سابقہ مٹی کے تجزیوں کا جائزہ لیں۔",
        "id": "شناخت",
        "no_records": "کوئی تجزیاتی ریکارڈ موجود نہیں۔",
        "chat_title": "آپ کا زرعی معاون",
        "chat_welcome": "السلام علیکم! مٹی، پی ایچ، غذائی اجزاء، فصلوں یا کھاد کے بارے میں سوال پوچھیں۔",
        "chat_placeholder": "اپنی مٹی کے بارے میں پوچھیں...",
        "send": "بھیجیں",
        "thinking": "جواب تیار ہو رہا ہے...",
        "chat_error": "رابطہ قائم نہیں ہو سکا۔ دوبارہ کوشش کریں۔",
        "empty_message": "براہ کرم اپنا سوال درج کریں۔",
        "long_message": "براہ کرم اپنا پیغام 2000 حروف سے کم رکھیں۔",
        "acidic": "تیزابی",
        "neutral": "غیر جانبدار",
        "alkaline": "قلوی",
        "low": "کم",
        "moderate": "درمیانی",
        "high": "زیادہ",
        "good": "اچھی",
        "needs_improvement": "بہتری کی ضرورت ہے",
        "moderate_condition": "درمیانی حالت",
        "good_condition": "اچھی حالت",
        "invalid_ph": "پی ایچ کی قدر 0 سے 14 کے درمیان ہونی چاہیے۔",
        "invalid_moisture": "نمی کی قدر 0 سے 100 کے درمیان ہونی چاہیے۔",
        "negative_values": "قدریں منفی نہیں ہو سکتیں۔",
        "invalid_soil": "مٹی کی قسم درست نہیں ہے۔",
        "invalid_crop": "فصل کا انتخاب درست نہیں ہے۔",
        "valid_numbers": "براہ کرم درست عددی معلومات درج کریں۔",
        "unexpected_error": "تجزیے کے دوران غیر متوقع خرابی پیش آئی۔",
        "report_not_found": "رپورٹ نہیں ملی۔",
        "report_title": "مٹی کے تجزیے کی رپورٹ",
        "report_id": "رپورٹ نمبر",
        "overall_status": "مجموعی حالت",
        "important_note": "اہم نوٹ",
        "manual_report": "یہ رپورٹ دستی طور پر درج کردہ معلومات پر مبنی ہے۔",
        "lab_note": "یہ مستند لیبارٹری ٹیسٹ کا متبادل نہیں ہے۔",
        "wheat": "گندم",
        "rice": "چاول",
        "cotton": "کپاس",
        "maize": "مکئی",
        "sugarcane": "گنا",
        "potato": "آلو",
        "nitrogen_low": "نائٹروجن کم ہو سکتی ہے۔ یوریا ایک عام کھاد کا انتخاب ہے۔",
        "phosphorus_low": "فاسفورس کم ہو سکتا ہے۔ ڈی اے پی ایک عام کھاد کا انتخاب ہے۔",
        "potassium_low": "پوٹاشیم کم ہو سکتا ہے۔ ایس او پی یا ایم او پی عام کھاد کے انتخاب ہیں۔",
        "nitrogen_good": "نائٹروجن کی مقدار نمائشی حد سے زیادہ ہے۔",
        "phosphorus_good": "فاسفورس کی مقدار نمائشی حد سے زیادہ ہے۔",
        "potassium_good": "پوٹاشیم کی مقدار نمائشی حد سے زیادہ ہے۔",
        "ph_acid_advice": "مٹی تیزابی ہے۔ مٹی کے ٹیسٹ کے بعد چونے کی ضرورت ہو سکتی ہے۔",
        "ph_neutral_advice": "مٹی کا پی ایچ عمومی طور پر مناسب حد میں ہے۔",
        "ph_alkaline_advice": "مٹی قلوی ہے۔ بعض سوڈک مٹیوں میں جپسم مددگار ہو سکتا ہے، پہلے ٹیسٹ کروائیں۔",
        "moisture_low_advice": "مٹی میں نمی کم ہے۔ آبپاشی اور نامیاتی مادے میں بہتری لائیں۔",
        "moisture_moderate_advice": "مٹی میں نمی درمیانی سطح پر ہے۔",
        "moisture_high_advice": "مٹی میں نمی زیادہ ہے۔ پانی کھڑا ہونے سے بچانے کے لیے نکاسی کا جائزہ لیں۔"
    }
}


def get_language():
    language = session.get("language", "English")
    return language if language in TRANSLATIONS else "English"


def get_translations():
    return TRANSLATIONS[get_language()]
def translate_value(value):
    if not value:
        return value

    if get_language() == "English":
        return value

    mapping = {
        "Acidic": "تیزابی",
        "Neutral": "غیر جانبدار",
        "Alkaline": "قلوی",
        "Low": "کم",
        "Moderate": "درمیانی",
        "High": "زیادہ",
        "Good": "اچھی",
        "Needs Improvement": "بہتری کی ضرورت ہے",
        "Moderate Condition": "درمیانی حالت",
        "Good Condition": "اچھی حالت",
        "Nitrogen": "نائٹروجن",
        "Phosphorus": "فاسفورس",
        "Potassium": "پوٹاشیم",
        "Wheat": "گندم",
        "Rice": "چاول",
        "Cotton": "کپاس",
        "Maize": "مکئی",
        "Sugarcane": "گنا",
        "Potato": "آلو",
        "Loamy": "زرخیز بھربھری مٹی",
        "Clay": "چکنی مٹی",
        "Sand": "ریتلی مٹی",
        "Sandy": "ریتلی مٹی",
        "Silty": "گاد والی مٹی"
    }

    return mapping.get(value, value)


@app.context_processor
def inject_language():
    language = get_language()

    return {
        "lang": language,
        "t": TRANSLATIONS[language],
        "direction": "rtl" if language == "Urdu" else "ltr",
        "translate_value": translate_value
    }


# ==========================================
# LANGUAGE SELECTOR
# ==========================================

@app.route("/set-language", methods=["GET", "POST"])
def set_language():

    selected = request.values.get("language", "English")

    if selected in TRANSLATIONS:
        session["language"] = selected

    next_page = request.values.get("next", "/")

    if not next_page.startswith("/") or next_page.startswith("//"):
        next_page = "/"

    return redirect(next_page)


# ==========================================
# DATABASE
# ==========================================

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


# ==========================================
# GEMINI AI
# ==========================================

def ask_ai(prompt):

    if not ai_client:
        if get_language() == "Urdu":
            return "جیمنی اے آئی کنفیگر نہیں ہے۔ اپنی .env فائل میں GEMINI_API_KEY چیک کریں۔"

        return "Gemini AI is not configured. Check GEMINI_API_KEY in your .env file."

    try:
        response = ai_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        return (
            getattr(response, "text", None)
            or "AI could not generate a response."
        )

    except Exception as error:
        print("Gemini API error:", error)

        if get_language() == "Urdu":
            return "اے آئی سروس فی الحال دستیاب نہیں۔ اپنی API Key، ماڈل اور انٹرنیٹ چیک کریں۔"

        return "AI service is temporarily unavailable. Check your API key, model name, and internet connection."


def generate_ai_recommendations(data):

    if get_language() == "Urdu":
        language_instruction = "Answer completely in Urdu using Urdu script."
    else:
        language_instruction = "Answer completely in simple English."

    prompt = f"""
You are SoilSense AI, an agricultural soil analysis assistant.

{language_instruction}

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

Do not invent laboratory results.
Do not provide exact fertilizer quantities or doses.
Mention that fertilizer quantities should be confirmed through
a proper soil test and local agricultural expert.
"""

    return ask_ai(prompt)


# ==========================================
# SOIL ANALYSIS
# ==========================================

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

    nutrient_data = [
        ("Nitrogen", nitrogen, 50, "Urea"),
        ("Phosphorus", phosphorus, 25, "DAP"),
        ("Potassium", potassium, 50, "SOP or MOP")
    ]

    for name, value, threshold, fertilizer in nutrient_data:

        low = value < threshold

        if low:
            advice = f"{name} may be low. {fertilizer} is a common fertilizer option."
        else:
            advice = f"{name} is above the demo threshold."

        nutrients.append({
            "name": name,
            "value": value,
            "status": "Low" if low else "Good",
            "advice": advice
        })

    low_count = sum(
        1 for item in nutrients
        if item["status"] == "Low"
    )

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


# ==========================================
# CROP PROFILES
# ==========================================

CROP_PROFILES = {

    "Wheat": {
        "ph": (5.5, 7.5),
        "moisture": (30, 60)
    },

    "Rice": {
        "ph": (5.5, 7.0),
        "moisture": (50, 80)
    },

    "Cotton": {
        "ph": (5.8, 8.0),
        "moisture": (25, 55)
    },

    "Maize": {
        "ph": (5.5, 7.5),
        "moisture": (35, 65)
    },

    "Sugarcane": {
        "ph": (6.0, 7.5),
        "moisture": (40, 70)
    },

    "Potato": {
        "ph": (5.0, 6.5),
        "moisture": (35, 65)
    }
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

    return sorted(
        results,
        key=lambda item: item["score"],
        reverse=True
    )
# ==========================================
# MAIN WEBSITE LAYOUT
# ==========================================

def layout(title, content):

    language = get_language()
    direction = "rtl" if language == "Urdu" else "ltr"
    t = get_translations()

    page = """
    <!DOCTYPE html>
    <html lang="{{ 'ur' if lang == 'Urdu' else 'en' }}"
          dir="{{ direction }}">

    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">

        <title>{{ title }}</title>

        <link rel="stylesheet"
              href="{{ url_for('static', filename='style.css') }}">

        <style>
            html[dir="rtl"] body {
                direction: rtl;
                text-align: right;
                font-family: Arial, 'Noto Naskh Arabic', sans-serif;
            }

            html[dir="rtl"] .header-inner,
            html[dir="rtl"] .header-inner nav {
                direction: rtl;
            }

            html[dir="rtl"] .ai-recommendation {
                border-left: none;
                border-right: 4px solid #15803d;
            }

            html[dir="rtl"] th,
            html[dir="rtl"] td {
                text-align: right;
            }

            .language-form {
                display: inline-flex;
                align-items: center;
                gap: 7px;
                margin: 0;
            }

            .language-form select {
                padding: 9px 12px;
                border: 1px solid #dce3df;
                border-radius: 8px;
                background: white;
                color: #14532d;
                font-weight: 600;
                cursor: pointer;
                outline: none;
                min-width: 105px;
            }

            .header-inner nav {
                display: flex;
                align-items: center;
                gap: 25px;
            }

            @media(max-width: 600px) {
                .header-inner nav {
                    gap: 10px;
                    flex-wrap: wrap;
                }

                .language-form select {
                    min-width: 85px;
                    padding: 7px;
                    font-size: 11px;
                }
            }
        </style>
    </head>

    <body>

        <header class="site-header">

            <div class="header-inner">

                <a class="brand" href="/">
                    🌱 SoilSense <span>AI</span>
                </a>

                <nav>

                    <a href="/">{{ t.dashboard }}</a>

                    <a href="/history">{{ t.history }}</a>

                    <form class="language-form"
                          action="/set-language"
                          method="POST">

                        <select name="language"
                                aria-label="{{ t.language }}"
                                onchange="this.form.submit()">

                            <option value="English"
                                {% if lang == 'English' %}selected{% endif %}>
                                English
                            </option>

                            <option value="Urdu"
                                {% if lang == 'Urdu' %}selected{% endif %}>
                                اردو
                            </option>

                        </select>

                        <input type="hidden"
                               name="next"
                               value="{{ request.full_path if request.query_string else request.path }}">

                    </form>

                </nav>

            </div>

        </header>

        <main class="page-content">
            {{ content|safe }}
        </main>

        <button class="chat-toggle"
                id="chatToggle"
                aria-label="Open AI assistant">
            ✦
        </button>

        <section class="chat-widget" id="chatWidget">

            <div class="chat-heading">

                <div>
                    <strong>{{ t.ai_assistant }}</strong>
                    <small>{{ t.chat_title }}</small>
                </div>

                <button id="chatClose"
                        aria-label="Close chat">×</button>

            </div>

            <div class="chat-messages" id="chatMessages">

                <div class="bot-message">
                    {{ t.chat_welcome }}
                </div>

            </div>

            <form id="chatForm" class="chat-form">

                <input id="chatInput"
                       type="text"
                       placeholder="{{ t.chat_placeholder }}"
                       autocomplete="off">

                <button type="submit">{{ t.send }}</button>

            </form>

        </section>

        <script>

        const toggle = document.getElementById("chatToggle");
        const widget = document.getElementById("chatWidget");
        const close = document.getElementById("chatClose");
        const form = document.getElementById("chatForm");
        const input = document.getElementById("chatInput");
        const messages = document.getElementById("chatMessages");

        const chatText = {
            thinking: {{ t.thinking|tojson }},
            error: {{ t.chat_error|tojson }}
        };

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
            loading.textContent = chatText.thinking;

            messages.appendChild(loading);

            messages.scrollTop = messages.scrollHeight;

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

                const data = await response.json();

                loading.textContent = data.reply || chatText.error;

            } catch (error) {

                loading.textContent = chatText.error;

            }

            messages.scrollTop = messages.scrollHeight;

        });

        </script>

    </body>
    </html>
    """

    return render_template_string(
        page,
        title=title,
        content=content,
        lang=language,
        direction=direction,
        t=t
    )


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/")
def index():

    conn = get_connection()

    total = conn.execute(
        "SELECT COUNT(*) FROM soil_history"
    ).fetchone()[0]

    average = conn.execute(
        "SELECT AVG(ph) FROM soil_history"
    ).fetchone()[0]

    land = conn.execute(
        "SELECT SUM(area) FROM soil_history"
    ).fetchone()[0]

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

    content = render_template(
        "index.html",
        stats=stats
    )

    return layout(
        "SoilSense AI Dashboard",
        content
    )


# ==========================================
# SOIL ANALYSIS
# ==========================================

@app.route("/analyze", methods=["POST"])
def analyze():

    t = get_translations()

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
            return t["invalid_ph"], 400

        if not 0 <= moisture <= 100:
            return t["invalid_moisture"], 400

        if min(nitrogen, phosphorus, potassium, area) < 0:
            return t["negative_values"], 400

        if soil_type not in ["Clay", "Sand", "Loamy", "Silty"]:
            return t["invalid_soil"], 400

        if crop not in CROP_PROFILES:
            return t["invalid_crop"], 400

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

        analysis = analyze_soil(
            ph,
            moisture,
            nitrogen,
            phosphorus,
            potassium
        )

        crops = crop_recommendations(ph, moisture)

        conn = get_connection()

        cursor = conn.execute("""
            INSERT INTO soil_history (
                date, ph, moisture, nitrogen, phosphorus, potassium,
                soil_type, crop, area, soil_status
            )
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
            analysis["overall_status"]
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

        content = render_template(
            "result.html",
            result=result
        )

        return layout(
            t["result_title"],
            content
        )

    except ValueError:
        return t["valid_numbers"], 400

    except Exception as error:

        print("Analysis error:", error)

        return t["unexpected_error"], 500
    # ==========================================
# ANALYSIS HISTORY
# ==========================================

@app.route("/history")
def history():

    conn = get_connection()

    records = conn.execute(
        "SELECT * FROM soil_history ORDER BY id DESC"
    ).fetchall()

    conn.close()

    content = render_template_string("""

    <section class="page-heading">

        <span class="eyebrow">{{ t.your_records }}</span>

        <h1>{{ t.history_title }}</h1>

        <p>{{ t.previous_records }}</p>

    </section>

    <section class="panel">

        <div class="table-wrap">

            <table>

                <thead>
                    <tr>
                        <th>{{ t.id }}</th>
                        <th>{{ t.date }}</th>
                        <th>{{ t.ph }}</th>
                        <th>{{ t.moisture }}</th>
                        <th>{{ t.crop }}</th>
                        <th>{{ t.soil_type }}</th>
                        <th>{{ t.status }}</th>
                        <th>{{ t.report }}</th>
                    </tr>
                </thead>

                <tbody>

                    {% for r in records %}

                    <tr>
                        <td>#{{ r.id }}</td>
                        <td>{{ r.date }}</td>
                        <td>{{ r.ph }}</td>
                        <td>{{ r.moisture }}%</td>
                        <td>{{ translate_value(r.crop) }}</td>
                        <td>{{ translate_value(r.soil_type) }}</td>

                        <td>
                            <span class="status-pill">
                                {{ translate_value(r.soil_status) }}
                            </span>
                        </td>

                        <td>
                            <a class="text-link"
                               href="/download-report/{{ r.id }}">
                                {{ t.pdf }}
                            </a>
                        </td>
                    </tr>

                    {% else %}

                    <tr>
                        <td colspan="8">
                            {{ t.no_records }}
                        </td>
                    </tr>

                    {% endfor %}

                </tbody>

            </table>

        </div>

    </section>

    """, records=records, t=get_translations(),
         translate_value=translate_value)

    return layout(
        get_translations()["history_title"],
        content
    )


# ==========================================
# PDF URDU FONT SUPPORT
# ==========================================

def prepare_pdf_font():

    font_candidates = [

        os.path.join(
            BASE_DIR,
            "static",
            "fonts",
            "NotoNaskhArabic-Regular.ttf"
        ),

        r"C:\Windows\Fonts\arial.ttf",

        r"C:\Windows\Fonts\ARIAL.TTF",

        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",

        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",

        "/usr/share/fonts/truetype/freefont/FreeSans.ttf"
    ]

    for font_path in font_candidates:

        if os.path.exists(font_path):

            try:

                pdfmetrics.registerFont(
                    TTFont("SoilSenseFont", font_path)
                )

                return True

            except Exception as error:

                print("PDF font error:", error)

    return False


def shape_urdu(text):

    text = str(text)

    try:

        import arabic_reshaper
        from bidi.algorithm import get_display

        reshaped = arabic_reshaper.reshape(text)

        return get_display(reshaped)

    except ImportError:

        return text


# ==========================================
# PDF REPORT
# ==========================================

@app.route("/download-report/<int:record_id>")
def download_report(record_id):

    language = get_language()
    t = get_translations()

    conn = get_connection()

    record = conn.execute(
        "SELECT * FROM soil_history WHERE id = ?",
        (record_id,)
    ).fetchone()

    conn.close()

    if not record:
        return t["report_not_found"], 404

    is_urdu = language == "Urdu"

    if is_urdu:

        font_ready = prepare_pdf_font()

        if not font_ready:
            return (
                "Urdu PDF font not found. Please add "
                "NotoNaskhArabic-Regular.ttf inside static/fonts "
                "and install arabic-reshaper and python-bidi.",
                500
            )

    buffer = BytesIO()

    pdf = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4

    y = height - 60

    pdf.setTitle("SoilSense Soil Analysis Report")

    font_name = "SoilSenseFont" if is_urdu else "Helvetica"

    bold_font = "SoilSenseFont" if is_urdu else "Helvetica-Bold"

    def draw_text(text, x, y_position, size=11, bold=False):

        text = str(text)

        if is_urdu:
            text = shape_urdu(text)

        pdf.setFont(
            bold_font if bold else font_name,
            size
        )

        if is_urdu:
            pdf.drawRightString(
                width - 50,
                y_position,
                text
            )
        else:
            pdf.drawString(
                x,
                y_position,
                text
            )

    def add_line(text, size=11, bold=False, gap=23):

        nonlocal y

        draw_text(
            text,
            55,
            y,
            size,
            bold
        )

        y -= gap

    # REPORT HEADER

    add_line("SoilSense AI", 20, True, 32)

    add_line(t["report_title"], 15, True, 35)

    # REPORT INFORMATION

    fields = [

        (t["report_id"], record["id"]),
        (t["date"], record["date"]),
        (t["ph"], record["ph"]),
        (t["moisture"], str(record["moisture"]) + "%"),
        (t["nitrogen"], record["nitrogen"]),
        (t["phosphorus"], record["phosphorus"]),
        (t["potassium"], record["potassium"]),
        (t["soil_type"], translate_value(record["soil_type"])),
        (t["current_crop"], translate_value(record["crop"])),

        (
            t["land_area"],
            str(record["area"]) + " " + t["acres"]
        ),

        (
            t["overall_status"],
            translate_value(record["soil_status"])
        )
    ]

    for label, value in fields:

        add_line(
            f"{label}: {value}",
            11,
            False,
            24
        )

        if y < 100:

            pdf.showPage()

            y = height - 60

    y -= 12

    add_line(t["important_note"], 12, True, 25)

    add_line(t["manual_report"], 10, False, 22)

    add_line(t["lab_note"], 10, False, 22)

    pdf.save()

    buffer.seek(0)

    filename = (
        f"SoilSense_Report_{record_id}_Urdu.pdf"
        if is_urdu
        else f"SoilSense_Report_{record_id}_English.pdf"
    )

    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf"
    )


# ==========================================
# AI CHAT ASSISTANT
# ==========================================

@app.route("/ask", methods=["POST"])
def ask():

    t = get_translations()

    body = request.get_json(silent=True) or {}

    message = str(
        body.get("message", "")
    ).strip()

    if not message:

        return jsonify({
            "reply": t["empty_message"]
        }), 400

    if len(message) > 2000:

        return jsonify({
            "reply": t["long_message"]
        }), 400

    language_instruction = (
        "Reply completely in Urdu using Urdu script."
        if get_language() == "Urdu"
        else "Reply completely in simple English."
    )

    prompt = f"""
You are SoilSense AI, a helpful agricultural assistant.

{language_instruction}

Answer questions about soil, pH, moisture, nutrients,
fertilizers, crops, and farming.

Do not claim to have measured soil yourself.
Do not invent laboratory results.
Do not provide unsupported fertilizer quantities or doses.

User question:
{message}
"""

    return jsonify({
        "reply": ask_ai(prompt)
    })


# ==========================================
# START APPLICATION
# ==========================================

if __name__ == "__main__":

    print("================================")
    print("       SoilSense AI Started")
    print("================================")
    print("Open: http://127.0.0.1:5000")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )