# ==============================
# 🧮 RULE-BASED ACTIVITY POINT ENGINE
# ==============================
def assign_activity_points(activity):
    category = activity.get("category")
    details = activity.get("details", {})
    points = 0

    if category == "Short_Term_Internship":
        points = 10 if details.get("days", 0) >= 10 else 0

    elif category == "Hackathons":
        points = 10

    elif category == "Paper_Presentation":
        points = 20 if details.get("winner") else 10

    return points
