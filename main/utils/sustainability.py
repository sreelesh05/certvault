# main/utils/sustainability.py

from collections import Counter

SUSTAINABILITY_MAP = {
    "nss": "social",
    "ncc": "social",
    "nso": "social",
    "union_club_activities": "social",
    "community": "social",

    "arts": "personal",
    "sports": "personal",
    "games": "personal",
    "cultural": "personal",

    "hackathon": "innovation",
    "startups_innovation": "innovation",
    "entrepreneurship": "innovation",

    "journal_publication": "research",
    "journal": "research",
    "paper": "research",
    "conference": "research",

    "skilling_certifications": "professional",
    "certification": "professional",
    "internship": "professional",
    "technical": "professional",
    "workshop": "professional",
    "course": "professional",
}


def normalize(value):
    return value.lower().strip() if value else ""


def detect_type(category, activity, achievement):
    text = normalize(category) + " " + normalize(activity) + " " + normalize(achievement)

    for key, val in SUSTAINABILITY_MAP.items():
        if key in text:
            return val

    if "research" in text or "publication" in text:
        return "research"
    if "hack" in text or "startup" in text:
        return "innovation"
    if "nss" in text or "volunteer" in text:
        return "social"

    return "professional"


def calculate_sustainability_metrics(certificates):

    counts = Counter()
    total_certificates = len(certificates)

    for cert in certificates:
        stype = detect_type(
            cert.category,
            cert.activity_type,
            cert.achievement_type
        )
        counts[stype] += 1

    def percentage(val):
        return min(100, int((val / 10) * 100))

    scores = {
        "social": percentage(counts["social"]),
        "innovation": percentage(counts["innovation"]),
        "research": percentage(counts["research"]),
        "professional": percentage(counts["professional"]),
        "personal": percentage(counts["personal"]),
        "total_certificates": total_certificates,
    }

    asi = (
        scores["research"] * 0.30 +
        scores["innovation"] * 0.25 +
        scores["social"] * 0.20 +
        scores["professional"] * 0.20 +
        scores["personal"] * 0.05
    )

    asi = round(min(100, asi), 1)

    if asi >= 75:
        level = "Sustainability Leader"
    elif asi >= 45:
        level = "Sustainable Contributor"
    else:
        level = "Green Beginner"

    active_dimensions = sum(1 for k in scores if k != "total_certificates" and scores[k] > 0)
    ratio = active_dimensions / 5

    if ratio >= 0.7:
        balance_status = "Balanced"
    elif ratio >= 0.4:
        balance_status = "Moderate"
    else:
        balance_status = "Highly Imbalanced"

    # Environmental impact
    paper_saved = total_certificates * 2
    admin_hours_saved = round(total_certificates * 0.2, 1)

    # Carbon calculation
    co2_per_sheet = 0.011
    co2_saved = round(paper_saved * co2_per_sheet, 2)

    tree_equivalent = round(co2_saved / 21, 3)

    # SDG Badges
    sdg_badges = set()

    if counts["social"] > 0:
        sdg_badges.add("🎓 SDG 4 – Quality Education")
    if counts["innovation"] > 0:
        sdg_badges.add("💡 SDG 9 – Innovation & Infrastructure")
    if counts["professional"] > 0:
        sdg_badges.add("💼 SDG 8 – Economic Growth")
    if total_certificates > 0:
        sdg_badges.add("♻️ SDG 12 – Responsible Consumption")

    # Achievement Badges
    achievements = []

    if total_certificates >= 5:
        achievements.append("📄 Paper Saver")

    if scores["social"] >= 40:
        achievements.append("🤝 Community Builder")

    if scores["innovation"] >= 40:
        achievements.append("💡 Innovation Catalyst")

    if scores["research"] >= 30:
        achievements.append("📚 Research Explorer")

    if balance_status == "Balanced":
        achievements.append("⚖ Balanced Achiever")

    # Recommendations
    recommendations = []

    if counts["research"] == 0:
        recommendations.append("Consider publishing a paper to improve research sustainability.")
    if counts["social"] == 0:
        recommendations.append("Participate in NSS/NCC/community engagement.")
    if counts["innovation"] == 0:
        recommendations.append("Join hackathons or innovation challenges.")
    if counts["professional"] == 0:
        recommendations.append("Take certification courses or internships.")

    if not recommendations:
        recommendations.append("Excellent balanced sustainability growth.")

    return {
        "scores": scores,
        "asi": asi,
        "level": level,
        "balance_status": balance_status,
        "paper_saved": paper_saved,
        "admin_hours_saved": admin_hours_saved,
        "co2_saved": co2_saved,
        "tree_equivalent": tree_equivalent,
        "sdg_badges": list(sdg_badges),
        "achievements": achievements,
        "recommendations": recommendations,
    }
