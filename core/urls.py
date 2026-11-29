"""
URL routing for the HireFlow core application.
"""

from django.urls import path
from core import views

urlpatterns = [
    # Public pages & job discovery
    path('', views.home, name='home'),
    path('jobs/', views.job_list, name='job_list'),
    path('jobs/sync-live/', views.refresh_live_jobs, name='refresh_live_jobs'),
    path('jobs/<int:pk>/', views.job_detail, name='job_detail'),

    # Authentication & registration
    path('register/candidate/', views.candidate_register, name='candidate_register'),
    path('register/recruiter/', views.recruiter_register, name='recruiter_register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),

    # Role-based dashboards & Candidate routes
    path('dashboard/', views.dashboard_redirect, name='dashboard_redirect'),
    path('candidate/dashboard/', views.candidate_dashboard, name='candidate_dashboard'),
    path('candidate/profile/', views.candidate_profile, name='candidate_profile'),
    path('candidate/applications/', views.candidate_applications, name='candidate_applications'),
    path('candidate/saved-jobs/', views.saved_jobs_list, name='saved_jobs_list'),
    path('candidate/interviews/', views.candidate_interviews, name='candidate_interviews'),
    path('jobs/<int:pk>/apply/', views.apply_for_job, name='apply_for_job'),
    path('jobs/<int:pk>/save/', views.toggle_save_job, name='toggle_save_job'),

    # Recruiter dashboard, company profile, job, applicant & interview management
    path('recruiter/dashboard/', views.recruiter_dashboard, name='recruiter_dashboard'),
    path('recruiter/profile/', views.recruiter_profile, name='recruiter_profile'),
    path('recruiter/jobs/', views.recruiter_jobs, name='recruiter_jobs'),
    path('recruiter/jobs/create/', views.job_create, name='job_create'),
    path('recruiter/jobs/<int:pk>/edit/', views.job_edit, name='job_edit'),
    path('recruiter/jobs/<int:pk>/delete/', views.job_delete, name='job_delete'),
    path('recruiter/jobs/<int:pk>/toggle/', views.job_toggle_active, name='job_toggle_active'),
    path('recruiter/jobs/<int:pk>/applicants/', views.job_applicants, name='job_applicants'),
    path('recruiter/applicants/', views.recruiter_applicants, name='recruiter_applicants'),
    path('recruiter/applications/<int:pk>/', views.applicant_detail, name='applicant_detail'),
    path('recruiter/applications/<int:pk>/status/', views.update_application_status, name='update_application_status'),
    path('recruiter/applications/<int:pk>/interview/schedule/', views.schedule_interview, name='schedule_interview'),
    path('recruiter/interviews/', views.recruiter_interviews, name='recruiter_interviews'),
    path('recruiter/interviews/<int:pk>/edit/', views.edit_interview, name='edit_interview'),
    path('recruiter/interviews/<int:pk>/cancel/', views.cancel_interview, name='cancel_interview'),
]
