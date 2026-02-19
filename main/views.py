# main/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.http import HttpResponse

import json
from collections import Counter

from .models import Certificate, Profile
from main.utils.certificate_pipeline import run_certificate_pipeline
from main.utils.rule_engine import assign_activity_points   # if used elsewhere
from main.utils.certificate_pipeline import calculate_ktu_points

# New sustainability utilities
from main.utils.sustainability import calculate_sustainability_metrics

# ======================================================
# UTILITY: SAFE LIST PARSER
# ======================================================
def safe_list(value):
    if not value:
        return []

    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]

    try:
        parsed = json.loads(value)
        if isinstance(parsed, list):
            return [str(v).strip() for v in parsed if str(v).strip()]
    except Exception:
        pass

    if isinstance(value, str):
        for sep in [";", ",", "|"]:
            if sep in value:
                return [v.strip() for v in value.split(sep) if v.strip()]
        return [value.strip()]

    return []


# ======================================================
# LOGIN
# ======================================================
def login_page(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        sustain_commitment = request.POST.get("sustain_commitment")

        try:
            user_obj = User.objects.get(email=email)
        except User.DoesNotExist:
            messages.error(request, "Email not found")
            return redirect("login")

        user = authenticate(
            request,
            username=user_obj.username,
            password=password
        )

        if user:
            login(request, user)

            # Ensure profile exists
            profile, created = Profile.objects.get_or_create(user=user)

            # Save commitment if checked
            if sustain_commitment:
                profile.sustainability_commitment = True
                profile.save()

            return redirect("dashboard")

        messages.error(request, "Invalid credentials")
        return redirect("login")

    return render(request, "login.html")



# ======================================================
# REGISTER
# ======================================================
def register_page(request):
    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        password = request.POST.get("password")

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists")
            return redirect("register")

        username = email.split("@")[0]

        User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=name
        )

        messages.success(request, "Account created")
        return redirect("login")

    return render(request, "register.html")


# ======================================================
# DASHBOARD
# ======================================================
@login_required(login_url="/login")
def dashboard(request):
    certificates = Certificate.objects.filter(user=request.user).order_by("-uploaded_at")
    total_points = sum(c.points for c in certificates)

    activity_counts = Counter(c.activity_type for c in certificates if c.activity_type)
    category_counts = Counter(c.category for c in certificates if c.category)

    # Add sustainability metrics (computed on the fly)
    sustainability = calculate_sustainability_metrics(list(certificates))

    return render(request, "dashboard.html", {
        "certificates": certificates,
        "total_points": total_points,
        "activity_counts": dict(activity_counts),
        "category_counts": dict(category_counts),
        # sustainability context keys (you didn't change templates; these are safe extra keys)
        "sustainability": sustainability,
    })


# ======================================================
# CERTIFICATE DETAIL (STUDENT)
# ======================================================
@login_required(login_url="/login")
def certificate_detail(request, pk):
    try:
        cert = Certificate.objects.get(id=pk, user=request.user)
    except Certificate.DoesNotExist:
        return HttpResponse("Not Found", status=404)

    return render(request, "certificate_detail.html", {"cert": cert})


# ======================================================
# UPLOAD CERTIFICATE (PIPELINE + RULE ENGINE)
# ======================================================
@login_required(login_url="/login")
def upload_page(request):
    if request.method == "POST":
        file = request.FILES.get("certificate")
        if not file:
            messages.error(request, "No file uploaded")
            return redirect("upload")

        cert = Certificate.objects.create(
            user=request.user,
            file=file
        )

        try:
            data = run_certificate_pipeline(cert.file.path)
        except Exception as e:
            cert.points = 0
            cert.save()
            messages.error(request, f"Processing failed: {e}")
            return redirect("dashboard")

        # ==================================================
        # 🔧 BUILD ACTIVITY OBJECT FOR KTU RULE ENGINE
        # ==================================================
        points = calculate_ktu_points(
            data.get("achievement_text", "") + " " +
            data.get("activity_type", "") + " " +
            data.get("category", "")
            )

        # ==================================================
        # SAVE TO DATABASE
        # ==================================================
        cert.student_name = data.get("student_name", "").title()
        cert.organization = data.get("organization", "").title()
        cert.activity_type = data.get("activity_type", "").title()
        cert.category = data.get("category", "").title()
        cert.achievement_text = data.get("achievement_text", "")
        cert.achievement_type = data.get("achievement_type", "").title()

        cert.points = points   # 🔥 RULE ENGINE WINS

        cert.strengths = json.dumps(safe_list(data.get("strengths")))
        cert.weaknesses = json.dumps(safe_list(data.get("weaknesses")))

        cert.save()
        messages.success(request, "Certificate uploaded successfully")
        return redirect("dashboard")

    return render(request, "upload.html")


# main/views.py (Partial - analytics_page function updated)
@login_required(login_url="/login")
def analytics_page(request):
    certificates = Certificate.objects.filter(user=request.user)

    total_points = sum(c.points for c in certificates)
    total_certificates = certificates.count()

    # KTU Milestone Progress Logic
    ktu_goal = 100
    progress_percentage = min(int((total_points / ktu_goal) * 100), 100)

    # Main Category Mapping
    main_categories = {
        "Sports, Arts & Cultural": 0,
        "NSS / NCC / Community": 0,
        "Health & Life Skills": 0,
        "Technical & Academic": 0,
        "Leadership & Management": 0,
        "Skilling / Internship / Innovation": 0,
        "English Proficiency": 0,
        "Aptitude Tests": 0,
    }

    uploads_by_month = Counter()
    strengths = []
    weaknesses = []

    for c in certificates:
        text = (c.category + " " + c.activity_type + " " + c.achievement_text).lower()

        if any(k in text for k in ["sports", "arts", "cultural", "magazine"]):
            main_categories["Sports, Arts & Cultural"] += 1
        elif any(k in text for k in ["nss", "ncc", "community", "blood"]):
            main_categories["NSS / NCC / Community"] += 1
        elif any(k in text for k in ["cpr", "first aid", "fire", "swimming"]):
            main_categories["Health & Life Skills"] += 1
        elif any(k in text for k in ["tech", "paper", "conference", "workshop"]):
            main_categories["Technical & Academic"] += 1
        elif any(k in text for k in ["union", "representative", "editor", "placement"]):
            main_categories["Leadership & Management"] += 1
        elif any(k in text for k in ["internship", "foss", "k-disc", "innovation"]):
            main_categories["Skilling / Internship / Innovation"] += 1
        elif any(k in text for k in ["toefl", "ielts", "pte"]):
            main_categories["English Proficiency"] += 1
        elif any(k in text for k in ["gre", "gate", "cat", "gmat"]):
            main_categories["Aptitude Tests"] += 1

        month = c.uploaded_at.strftime("%b %Y")
        uploads_by_month[month] += 1
        strengths.extend(safe_list(c.strengths))
        weaknesses.extend(safe_list(c.weaknesses))

    suggestions = []
    if main_categories["Technical & Academic"] < 2:
        suggestions.append("Try participating in more technical events.")
    if main_categories["NSS / NCC / Community"] == 0:
        suggestions.append("Consider community engagement for better balance.")
    if not suggestions:
        suggestions.append("Excellent activity distribution.")

    sustainability = calculate_sustainability_metrics(list(certificates))

    return render(request, "analytics.html", {
        "category_labels": list(main_categories.keys()),
        "category_values": list(main_categories.values()),
        "upload_labels": list(uploads_by_month.keys()),
        "upload_values": list(uploads_by_month.values()),
        "strengths": strengths,
        "weaknesses": weaknesses,
        "suggestions": suggestions,
        "sustainability": sustainability,
        "total_points": total_points,
        "total_certificates": total_certificates,
        "ktu_progress": progress_percentage,
        "sdg_data": {
            "4": main_categories["Technical & Academic"] + main_categories["English Proficiency"],
            "8": main_categories["Skilling / Internship / Innovation"],
            "9": main_categories["Technical & Academic"],
            "12": total_certificates,  # Digital records impact
            "17": main_categories["NSS / NCC / Community"]
        }
    })



# ======================================================
# PROFILE
# ======================================================
@login_required(login_url="/login")
def profile_page(request):

    # Safe get or create
    profile, created = Profile.objects.get_or_create(user=request.user)

    # 🌱 HANDLE TOGGLE
    if request.method == "POST":
        commitment = request.POST.get("commitment") == "on"
        profile.sustainability_commitment = commitment
        profile.save()
        return redirect("profile")

    certificates = Certificate.objects.filter(user=request.user).order_by("-uploaded_at")

    total_points = sum(c.points for c in certificates)
    total_certificates = certificates.count()

    # ================= QUICK STATS =================
    technical = 0
    non_technical = 0
    leadership = 0
    internship = 0

    uploads_by_month = Counter()
    category_counter = Counter()

    for c in certificates:
        text = (c.category + " " + c.activity_type + " " + c.achievement_text).lower()

        if any(k in text for k in ["tech", "paper", "conference", "workshop"]):
            technical += 1
        else:
            non_technical += 1

        if any(k in text for k in ["union", "representative", "editor", "placement"]):
            leadership += 1

        if any(k in text for k in ["internship", "foss", "k-disc", "innovation"]):
            internship += 1

        if c.category:
            category_counter[c.category] += 1

        month = c.uploaded_at.strftime("%b %Y")
        uploads_by_month[month] += 1

    # ================= HIGHLIGHTS =================
    highest_category = None
    if category_counter:
        highest_category = max(category_counter, key=category_counter.get)

    top_month = None
    if uploads_by_month:
        top_month = max(uploads_by_month, key=uploads_by_month.get)

    # ================= RECENT =================
    recent_certificates = certificates[:5]

    # ================= SUSTAINABILITY =================
    sustainability = calculate_sustainability_metrics(list(certificates))

    return render(request, "profile.html", {
        "user": request.user,
        "total_points": total_points,
        "total_certificates": total_certificates,

        "technical_count": technical,
        "non_technical_count": non_technical,
        "leadership_count": leadership,
        "internship_count": internship,

        "highest_category": highest_category,
        "top_month": top_month,

        "recent_certificates": recent_certificates,

        "upload_labels": list(uploads_by_month.keys()),
        "upload_values": list(uploads_by_month.values()),

        "sustainability": sustainability,
        "commitment_status": profile.sustainability_commitment,
    })


# ======================================================
# TEACHER DASHBOARD
# ======================================================
@login_required(login_url="/login")
def teacher_dashboard(request):
    if not hasattr(request.user, "profile") or not request.user.profile.is_teacher:
        return HttpResponse("Unauthorized", status=403)

    certificates = Certificate.objects.all().order_by("-uploaded_at")

    return render(request, "teacher_dashboard.html", {
        "certificates": certificates
    })


@login_required(login_url="/login")
def teacher_certificate_detail(request, pk):
    try:
        cert = Certificate.objects.get(id=pk)
    except Certificate.DoesNotExist:
        return HttpResponse("Not Found", status=404)

    return render(request, "teacher_certificate_detail.html", {"cert": cert})


# ======================================================
# LOGOUT
# ======================================================
def logout_user(request):
    logout(request)
    return redirect("login")

# ======================================================
# SUSTAINABILITY PAGE
# ======================================================
@login_required(login_url="/login")
def profile_page(request):

    # ✅ Safe get or create profile
    profile, created = Profile.objects.get_or_create(user=request.user)

    # 🌱 HANDLE TOGGLE
    if request.method == "POST":
        commitment = request.POST.get("commitment") == "on"
        profile.sustainability_commitment = commitment
        profile.save()
        return redirect("profile")

    certificates = Certificate.objects.filter(user=request.user).order_by("-uploaded_at")
    total_points = sum(c.points for c in certificates)

    category_counts = Counter()
    strengths = []
    weaknesses = []

    for c in certificates:
        if c.category:
            category_counts[c.category.lower()] += 1
        strengths.extend(safe_list(c.strengths))
        weaknesses.extend(safe_list(c.weaknesses))

    sustainability = calculate_sustainability_metrics(list(certificates))

    return render(request, "profile.html", {
        "user": request.user,
        "total_points": total_points,
        "category_counts": dict(category_counts),
        "strengths": strengths,
        "weaknesses": weaknesses,
        "sustainability": sustainability,
        "commitment_status": profile.sustainability_commitment,
    })
# ======================================================
# SUSTAINABILITY PAGE
# ======================================================
@login_required(login_url="/login")
def sustainability_page(request):
    certificates = Certificate.objects.filter(user=request.user)

    sustainability = calculate_sustainability_metrics(list(certificates))

    return render(request, "sustainability.html", {
        "sustainability": sustainability,
    })

# RESUME BUILDER

@login_required(login_url="/login")
def resume_builder(request):
    """
    Automatically generates a professional resume based on vaulted certificates.
    """
    certificates = Certificate.objects.filter(user=request.user).order_by("-uploaded_at")
    
    # Career Sections
    work_experience = []
    projects_technical = []
    skills = set()
    achievements = []

    for c in certificates:
        # Extract skills from the AI-generated strengths
        cert_skills = safe_list(c.strengths)
        skills.update(cert_skills)

        # Content for specific sections
        text_blob = (f"{c.category} {c.activity_type} {c.achievement_text}").lower()
        
        entry = {
            "title": c.activity_type or "Professional Activity",
            "org": c.organization or "Various Organizations",
            "desc": c.achievement_text,
            "date": c.uploaded_at.strftime("%Y"),
            "points": c.points
        }

        # Categorization Logic
        if "internship" in text_blob or "job" in text_blob:
            work_experience.append(entry)
        elif any(k in text_blob for k in ["tech", "innovation", "project", "workshop"]):
            projects_technical.append(entry)
        else:
            achievements.append(entry)

    context = {
        "user": request.user,
        "experience": work_experience,
        "projects": projects_technical,
        "achievements": achievements,
        "skills": sorted(list(skills))[:15], # Limit for visual clarity
        "total_points": sum(c.points for c in certificates)
    }

    return render(request, "resume.html", context)

