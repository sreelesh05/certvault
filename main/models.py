from django.db import models
from django.contrib.auth.models import User


class Certificate(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    file = models.ImageField(upload_to="certificates/")
    extracted_text = models.TextField(blank=True, null=True)
    group = models.CharField(max_length=20, default="", blank=True)

    student_name = models.CharField(max_length=255, blank=True)
    activity_type = models.CharField(max_length=255, blank=True)
    category = models.CharField(max_length=255, blank=True)
    organization = models.CharField(max_length=255, blank=True)
    achievement_text = models.TextField(default="", blank=True)
    achievement_type = models.CharField(max_length=255, default="", blank=True)
    strengths = models.TextField(default="", blank=True)
    weaknesses = models.TextField(default="", blank=True)
    sustainability_commitment = models.BooleanField(default=False)
    points = models.IntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student_name} - {self.activity_type}"


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    is_teacher = models.BooleanField(default=False)
    sustainability_commitment = models.BooleanField(default=False)

    # Academic details (added for registration)
    college_name = models.CharField(max_length=255, blank=True, default="")
    department = models.CharField(max_length=255, blank=True, default="")
    class_name = models.CharField(max_length=50, blank=True, default="")   # e.g. S5-A
    semester = models.CharField(max_length=10, blank=True, default="")
    roll_number = models.CharField(max_length=50, blank=True, default="")

    def __str__(self):
        return self.user.username
