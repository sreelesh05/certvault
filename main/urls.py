from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing, name='index'),              
    path('login/', views.login_page, name='login'),
    path('register/', views.register_page, name='register'),
    path('logout/', views.logout_user, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('upload/', views.upload_page, name='upload'),
    path('analytics/', views.analytics_page, name='analytics'),
    path('profile/', views.profile_page, name='profile'),
    path('teacher/', views.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/certificate/<int:pk>/', views.teacher_certificate_detail, name='teacher_certificate_detail'),
    path('certificate/<int:pk>/', views.certificate_detail, name='certificate_detail'),
    path('sustainability/', views.sustainability_page, name='sustainability'),
    path('resume/', views.resume_builder, name='resume'),
]
