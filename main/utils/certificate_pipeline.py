import os
import json
import requests
from PIL import Image
from django.conf import settings
from openai import OpenAI

client = OpenAI(api_key=settings.OPENAI_API_KEY)
OCR_URL = settings.OCR_URL


# ======================================================
# IMAGE COMPRESSION
# ======================================================
def compress_image(input_path, output_path, max_size_kb=900):
    img = Image.open(input_path).convert("RGB")
    quality = 90
    while True:
        img.save(output_path, format="JPEG", quality=quality)
        if os.path.getsize(output_path) / 1024 <= max_size_kb or quality <= 30:
            break
        quality -= 5
    return output_path


# ======================================================
# OCR
# ======================================================
def ocr_space(image_path):
    with open(image_path, "rb") as f:
        response = requests.post(
            OCR_URL,
            files={"file": f},
            data={
                "apikey": settings.OCR_API_KEY,
                "language": "eng",
                "OCREngine": 2,
            },
        )
    return response.json().get("ParsedResults", [{}])[0].get("ParsedText", "")


# ======================================================
# SAFE JSON
# ======================================================
def safe_json_parse(text):
    try:
        return json.loads(text)
    except Exception:
        return {}


# ======================================================
# GPT – KTU POINTS + FEEDBACK
# ======================================================
def ai_verify(certificate_text):
    prompt = f"""
You are a strict evaluator of the KTU Activity Points Handbook (2024).

Rules:
- Return ONLY JSON
- No explanation
- No markdown

JSON format:
{{
  "category": "",
  "activity_type": "",
  "points": 0,
  "strengths": [],
  "weaknesses": []
}}

Certificate Text:
{certificate_text}
"""


    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt
    )

    raw = response.output_text
    return extract_json(raw)



# ======================================================
# GPT – PROFILE DATA EXTRACTION
# ======================================================
def analyze_certificate_with_gpt(text):
    prompt = f"""
Extract ONLY factual data from the certificate.

Rules:
- Return ONLY JSON
- No explanation

JSON:
{{
  "student_name": "",
  "organization": "",
  "achievement_text": "",
  "achievement_type": ""
}}

Certificate Text:
{text}
"""

    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt
    )

    raw = response.output_text
    return extract_json(raw)



# ======================================================
# 🚀 FINAL PIPELINE
# ======================================================
def run_certificate_pipeline(image_path):
    compressed = image_path.replace(".jpg", "_compressed.jpg")
    compress_image(image_path, compressed)

    ocr_text = ocr_space(compressed)
    if not ocr_text.strip():
        raise Exception("OCR failed")

    ai_result = ai_verify(ocr_text)
    profile_data = analyze_certificate_with_gpt(ocr_text)


    return {
        "student_name": profile_data.get("student_name", ""),
        "organization": profile_data.get("organization", ""),
        "achievement_text": profile_data.get("achievement_text", ""),
        "achievement_type": profile_data.get("achievement_type", ""),
        "activity_type": ai_result.get("activity_type", ""),
        "category": ai_result.get("category", ""),
        "points": int(ai_result.get("points", 0)),
        "strengths": ai_result.get("strengths", []),
        "weaknesses": ai_result.get("weaknesses", []),
    }
import re

def extract_json(text):
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group())
    except json.JSONDecodeError:
        return {}
    
def calculate_ktu_points(certificate_text):
    handbook = """
Group I: Sports, Arts, Cultural, and Social Activities
- College Events: 5 points
- Zonal: 10 points
- State: 20 points
- National/International: Participation points
- Winners: 10–20 points

NSS/NCC:
- Community Service 2 days: 5
- One week: 10
- Blood Donation: 5
- NSS 2 years: 30
- NCC B: 10, NCC C: 20

Health & Safety:
- CPR/BLS/Fire Safety: 5
- Swimming certification: 10

Group II:
- Techfest participation: 10–30
- IIT/NIT/NIRF Workshops: 5
- Paper presentation: 10 (winner: 20)
- Short-term internship (≥10 days): 10

Group III:
- IELTS: 20–30
- TOEFL: 15–30
- GRE/GATE/CAT/GMAT as per handbook
"""

    prompt = f"""
You are an evaluator strictly following the KTU Activity Points Handbook (2024).

Rules:
- Award points ONLY if eligible
- Internship must be minimum 10 working days
- Participation ≠ Winner
- Return ONLY an integer
- No explanation
- No JSON
- No text

KTU Handbook:
{handbook}

Certificate Text:
{certificate_text}
"""

    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt
    )

    try:
        return int(response.output_text.strip())
    except:
        return 0
