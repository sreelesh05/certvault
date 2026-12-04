# main/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.http import HttpResponse

import json
from collections import Counter, defaultdict

from .models import Certificate, Profile
from main.utils.certificate_pipeline import run_certificate_pipeline
from main.utils.rule_engine import assign_activity_points
from main.utils.certificate_pipeline import calculate_ktu_points
from main.utils.sustainability import calculate_sustainability_metrics



# ─────────────────────────────────────────────────
# UTILITY
# ─────────────────────────────────────────────────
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


# ─────────────────────────────────────────────────
# CUSTOM 404
# ─────────────────────────────────────────────────
def page_not_found(request, exception=None):
    return render(request, "404.html", status=404)


# ─────────────────────────────────────────────────
# LOGIN
# ─────────────────────────────────────────────────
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
        user = authenticate(request, username=user_obj.username, password=password)
        if user:
            login(request, user)
            profile, _ = Profile.objects.get_or_create(user=user)
            if sustain_commitment:
                profile.sustainability_commitment = True
                profile.save()
            return redirect("dashboard")
        messages.error(request, "Invalid credentials")
        return redirect("login")
    return render(request, "login.html")


# ─────────────────────────────────────────────────
# REGISTER
# ─────────────────────────────────────────────────
def register_page(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")
        college_name = request.POST.get("college_name", "").strip()
        department = request.POST.get("department", "").strip()
        class_name = request.POST.get("class_name", "").strip()
        semester = request.POST.get("semester", "").strip()
        roll_number = request.POST.get("roll_number", "").strip()
        sustain = request.POST.get("sustainability_commitment") == "on"

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.")
            return redirect("register")
        if password != confirm:
            messages.error(request, "Passwords do not match.")
            return redirect("register")

        # Build unique username from email
        base_uname = email.split("@")[0]
        uname = base_uname
        counter = 1
        while User.objects.filter(username=uname).exists():
            uname = f"{base_uname}{counter}"
            counter += 1

        parts = name.split(" ", 1)
        first = parts[0]
        last = parts[1] if len(parts) > 1 else ""
        user = User.objects.create_user(
            username=uname, email=email, password=password,
            first_name=first, last_name=last
        )
        # Profile is auto-created via signal; update fields
        profile = user.profile
        profile.sustainability_commitment = sustain
        profile.college_name = college_name
        profile.department = department
        profile.class_name = class_name
        profile.semester = semester
        profile.roll_number = roll_number
        profile.save()

        messages.success(request, "Account created! Please sign in.")
        return redirect("login")
    return render(request, "register.html")


# ─────────────────────────────────────────────────
# DASHBOARD (STUDENT)
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def dashboard(request):
    certificates = Certificate.objects.filter(user=request.user).order_by("-uploaded_at")
    total_points = sum(c.points for c in certificates)
    activity_counts = Counter(c.activity_type for c in certificates if c.activity_type)
    category_counts = Counter(c.category for c in certificates if c.category)
    sustainability = calculate_sustainability_metrics(list(certificates))
    return render(request, "dashboard.html", {
        "certificates": certificates,
        "total_points": total_points,
        "activity_counts": dict(activity_counts),
        "category_counts": dict(category_counts),
        "sustainability": sustainability,
    })


# ─────────────────────────────────────────────────
# CERTIFICATE DETAIL (STUDENT)
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def certificate_detail(request, pk):
    try:
        cert = Certificate.objects.get(id=pk, user=request.user)
    except Certificate.DoesNotExist:
        return page_not_found(request)
    return render(request, "certificate_detail.html", {"cert": cert})


# ─────────────────────────────────────────────────
# UPLOAD
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def upload_page(request):
    if request.method == "POST":
        file = request.FILES.get("certificate")
        if not file:
            messages.error(request, "No file uploaded")
            return redirect("upload")
        cert = Certificate.objects.create(user=request.user, file=file)
        try:
            data = run_certificate_pipeline(cert.file.path)
        except Exception as e:
            cert.points = 0
            cert.save()
            messages.error(request, f"Processing failed: {e}")
            return redirect("dashboard")
        points = calculate_ktu_points(
            data.get("achievement_text", "") + " " +
            data.get("activity_type", "") + " " +
            data.get("category", "")
        )
        cert.student_name     = data.get("student_name", "").title()
        cert.organization     = data.get("organization", "").title()
        cert.activity_type    = data.get("activity_type", "").title()
        cert.category         = data.get("category", "").title()
        cert.achievement_text = data.get("achievement_text", "")
        cert.achievement_type = data.get("achievement_type", "").title()
        cert.points           = points
        cert.strengths        = json.dumps(safe_list(data.get("strengths")))
        cert.weaknesses       = json.dumps(safe_list(data.get("weaknesses")))
        cert.save()
        messages.success(request, "Certificate uploaded successfully")
        return redirect("dashboard")
    return render(request, "upload.html")


# ─────────────────────────────────────────────────
# ANALYTICS
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def analytics_page(request):
    certificates = Certificate.objects.filter(user=request.user)
    total_points = sum(c.points for c in certificates)
    total_certificates = certificates.count()
    ktu_goal = 100
    progress_percentage = min(int((total_points / ktu_goal) * 100), 100)
    main_categories = {
        "Sports, Arts & Cultural": 0, "NSS / NCC / Community": 0,
        "Health & Life Skills": 0, "Technical & Academic": 0,
        "Leadership & Management": 0, "Skilling / Internship / Innovation": 0,
        "English Proficiency": 0, "Aptitude Tests": 0,
    }
    uploads_by_month = Counter()
    strengths, weaknesses = [], []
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
        uploads_by_month[c.uploaded_at.strftime("%b %Y")] += 1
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
        "strengths": strengths, "weaknesses": weaknesses, "suggestions": suggestions,
        "sustainability": sustainability,
        "total_points": total_points, "total_certificates": total_certificates,
        "ktu_progress": progress_percentage,
        "sdg_data": {
            "4": main_categories["Technical & Academic"] + main_categories["English Proficiency"],
            "8": main_categories["Skilling / Internship / Innovation"],
            "9": main_categories["Technical & Academic"], "12": total_certificates,
            "17": main_categories["NSS / NCC / Community"]
        }
    })


# ─────────────────────────────────────────────────
# PROFILE  (fixed – was duplicated before)
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def profile_page(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        commitment = request.POST.get("commitment") == "on"
        profile.sustainability_commitment = commitment
        profile.save()
        return redirect("profile")
    certificates = Certificate.objects.filter(user=request.user).order_by("-uploaded_at")
    total_points = sum(c.points for c in certificates)
    total_certificates = certificates.count()
    technical = non_technical = leadership = internship = 0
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
        uploads_by_month[c.uploaded_at.strftime("%b %Y")] += 1
    highest_category = max(category_counter, key=category_counter.get) if category_counter else None
    top_month = max(uploads_by_month, key=uploads_by_month.get) if uploads_by_month else None
    recent_certificates = certificates[:5]
    sustainability = calculate_sustainability_metrics(list(certificates))
    return render(request, "profile.html", {
        "user": request.user, "total_points": total_points,
        "total_certificates": total_certificates,
        "technical_count": technical, "non_technical_count": non_technical,
        "leadership_count": leadership, "internship_count": internship,
        "highest_category": highest_category, "top_month": top_month,
        "recent_certificates": recent_certificates,
        "upload_labels": list(uploads_by_month.keys()),
        "upload_values": list(uploads_by_month.values()),
        "sustainability": sustainability,
        "commitment_status": profile.sustainability_commitment,
        "category_counts": dict(category_counter),
    })


# ─────────────────────────────────────────────────
# TEACHER DASHBOARD  (fully enhanced)
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def teacher_dashboard(request):
    if not hasattr(request.user, "profile") or not request.user.profile.is_teacher:
        return page_not_found(request)

    # ── Aggregate all certs, group by class → student ──
    all_certs = (Certificate.objects
                 .all()
                 .select_related("user")
                 .order_by("group", "user__first_name", "-uploaded_at"))

    raw = defaultdict(lambda: defaultdict(list))
    for cert in all_certs:
        group_name = cert.group.strip() if cert.group and cert.group.strip() else "Unassigned"
        raw[group_name][cert.user].append(cert)

    class_data = []
    total_students_all = 0
    total_certs_all = 0

    for class_name in sorted(raw.keys()):
        students_map = raw[class_name]
        student_list = []
        for student in sorted(students_map.keys(), key=lambda u: u.first_name.lower()):
            certs = students_map[student]
            tp = sum(c.points for c in certs)
            student_list.append({
                "user": student,
                "certs": certs,
                "total_points": tp,
                "cert_count": len(certs),
                "latest_upload": certs[0].uploaded_at if certs else None,
                "top_category": Counter(c.category for c in certs if c.category).most_common(1)[0][0]
                                 if any(c.category for c in certs) else "—",
            })
        class_total_certs = sum(s["cert_count"] for s in student_list)
        class_avg_pts = (sum(s["total_points"] for s in student_list) // len(student_list)
                         if student_list else 0)
        class_data.append({
            "name": class_name,
            "students": student_list,
            "student_count": len(student_list),
            "total_certs": class_total_certs,
            "avg_points": class_avg_pts,
        })
        total_students_all += len(student_list)
        total_certs_all += class_total_certs

    # ── Summary stats ──
    top_students = sorted(
        [s for cd in class_data for s in cd["students"]],
        key=lambda s: s["total_points"], reverse=True
    )[:5]

    # ── Recent uploads across all students ──
    recent_certs = Certificate.objects.all().select_related("user").order_by("-uploaded_at")[:10]

    return render(request, "teacher_dashboard.html", {
        "class_data": class_data,
        "total_students": total_students_all,
        "total_certs": total_certs_all,
        "total_classes": len(class_data),
        "top_students": top_students,
        "recent_certs": recent_certs,
    })


# ─────────────────────────────────────────────────
# TEACHER CERTIFICATE DETAIL
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def teacher_certificate_detail(request, pk):
    try:
        cert = Certificate.objects.get(id=pk)
    except Certificate.DoesNotExist:
        return page_not_found(request)
    return render(request, "teacher_certificate_detail.html", {"cert": cert})


# ─────────────────────────────────────────────────
# LOGOUT
# ─────────────────────────────────────────────────
def logout_user(request):
    logout(request)
    return redirect("login")


# ─────────────────────────────────────────────────
# SUSTAINABILITY
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def sustainability_page(request):
    certificates = Certificate.objects.filter(user=request.user)
    sustainability = calculate_sustainability_metrics(list(certificates))
    return render(request, "sustainability.html", {"sustainability": sustainability})


# ─────────────────────────────────────────────────
# RESUME BUILDER
# ─────────────────────────────────────────────────
@login_required(login_url="/login")
def resume_builder(request):
    certificates = Certificate.objects.filter(user=request.user).order_by("-uploaded_at")
    work_experience, projects_technical, achievements = [], [], []
    skills = set()
    for c in certificates:
        cert_skills = safe_list(c.strengths)
        skills.update(cert_skills)
        text_blob = (f"{c.category} {c.activity_type} {c.achievement_text}").lower()
        entry = {
            "title": c.activity_type or "Professional Activity",
            "org": c.organization or "Various Organizations",
            "desc": c.achievement_text,
            "date": c.uploaded_at.strftime("%Y"),
            "points": c.points
        }
        if "internship" in text_blob or "job" in text_blob:
            work_experience.append(entry)
        elif any(k in text_blob for k in ["tech", "innovation", "project", "workshop"]):
            projects_technical.append(entry)
        else:
            achievements.append(entry)
    return render(request, "resume.html", {
        "user": request.user,
        "experience": work_experience,
        "projects": projects_technical,
        "achievements": achievements,
        "skills": sorted(list(skills))[:15],
        "total_points": sum(c.points for c in certificates),
    })

def landing(request):
    return render(request, 'index.html')
