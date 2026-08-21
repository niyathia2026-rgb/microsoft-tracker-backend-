import os
import json
import urllib.request
import urllib.error
from flask import Flask, jsonify, request

app = Flask(__name__)


MS_LEARNING_DATA = {
    "track_categories": [
        {"id": "cloud-infrastructure", "title": "Cloud Computing & Azure"},
        {"id": "ai-data-science", "title": "AI, ML & Data Analytics"}
    ],
    "courses": [
        {"id": "az-900", "category_id": "cloud-infrastructure", "title": "Microsoft Azure Fundamentals (AZ-900)", "prerequisites": []},
        {"id": "az-104", "category_id": "cloud-infrastructure", "title": "Microsoft Azure Administrator (AZ-104)", "prerequisites": ["az-900"]},
        {"id": "az-305", "category_id": "cloud-infrastructure", "title": "Microsoft Azure Solutions Architect (AZ-305)", "prerequisites": ["az-104"]},
        {"id": "ai-900", "category_id": "ai-data-science", "title": "Microsoft Azure AI Fundamentals (AI-900)", "prerequisites": []},
        {"id": "ai-102", "category_id": "ai-data-science", "title": "Microsoft Azure AI Engineer (AI-102)", "prerequisites": ["ai-900"]}
    ]
}

STUDENT_COMPLETIONS = {}


def evaluate_course_state(course, completed_course_ids):
    if course["id"] in completed_course_ids:
        return "completed"

    needed_prereqs = course.get("prerequisites", [])
    if all(req_id in completed_course_ids for req_id in needed_prereqs):
        return "available"

    return "locked"

@app.route("/api/categories", methods=["GET"])
def fetch_categories():
    return jsonify({"categories": MS_LEARNING_DATA["track_categories"]}), 200

@app.route("/api/categories/<cat_id>/courses", methods=["GET"])
def fetch_category_courses(cat_id):
    filtered_courses = [c for c in MS_LEARNING_DATA["courses"] if c["category_id"] == cat_id]
    return jsonify({"courses": filtered_courses}), 200


@app.route("/api/student-roadmap/<student_id>/<cat_id>", methods=["GET"])
def fetch_student_roadmap(student_id, cat_id):
    finished_ids = STUDENT_COMPLETIONS.get(student_id, set())
    category_courses = [c for c in MS_LEARNING_DATA["courses"] if c["category_id"] == cat_id]

    roadmap_list = []
    for course in category_courses:
        state = evaluate_course_state(course, finished_ids)
        roadmap_list.append({
            "course_id": course["id"],
            "title": course["title"],
            "prerequisites": course["prerequisites"],
            "state": state
        })

    return jsonify({
        "student_id": student_id,
        "category_id": cat_id,
        "roadmap": roadmap_list
    }), 200

@app.route("/api/mark-passed", methods=["POST"])
def record_course_pass():
    payload = request.get_json() or {}
    student_id = payload.get("student_id")
    course_id = payload.get("course_id")

    if not student_id or not course_id:
        return jsonify({"error": "Both student_id and course_id must be provided"}), 400

    if student_id not in STUDENT_COMPLETIONS:
        STUDENT_COMPLETIONS[student_id] = set()

    STUDENT_COMPLETIONS[student_id].add(course_id)
    return jsonify({
        "status": "success",
        "message": f"Successfully updated student records for course {course_id}",
        "passed_courses": list(STUDENT_COMPLETIONS[student_id])
    }), 200

@app.route("/api/ai-guidance", methods=["POST"])
def get_ai_guidance():
    payload = request.get_json() or {}
    target_course_id = payload.get("course_id")
    passed_courses = payload.get("passed_courses", [])

    default_guidance = f"Completing {target_course_id} is recommended as your logical next step based on your current achievements."

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return jsonify({"course_id": target_course_id, "explanation": default_guidance}), 200

    prompt = f"In 1-2 short and inspiring sentences, explain why a student who finished {passed_courses} should pursue {target_course_id} next."
    endpoint_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"

    request_body = {
        "contents": [{"parts": [{"text": prompt}]}]
    }

    try:
        req = urllib.request.Request(
            endpoint_url,
            data=json.dumps(request_body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            result = json.loads(response.read().decode("utf-8"))
            ai_text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
            return jsonify({"course_id": target_course_id, "explanation": ai_text}), 200
    except Exception:
        return jsonify({"course_id": target_course_id, "explanation": default_guidance}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)