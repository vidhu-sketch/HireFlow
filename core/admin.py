"""
Django Admin configuration for HireFlow models.
"""

from django.contrib import admin
from core.models import Application, Interview, Job, Profile, SavedJob


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'location', 'company_name', 'created_at')
    list_filter = ('role', 'created_at')
    search_fields = ('user__username', 'user__email', 'company_name', 'location', 'skills')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'company_name',
        'recruiter',
        'source_name',
        'is_external',
        'category',
        'employment_type',
        'remote_type',
        'deadline',
        'is_active',
        'created_at',
    )
    list_filter = ('is_external', 'source_name', 'category', 'employment_type', 'experience_level', 'remote_type', 'is_active')
    search_fields = ('title', 'company_name', 'location', 'skills_required', 'description')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('candidate', 'job', 'status', 'applied_at', 'updated_at')
    list_filter = ('status', 'applied_at')
    search_fields = ('candidate__username', 'candidate__email', 'job__title', 'job__company_name')
    readonly_fields = ('applied_at', 'updated_at')


@admin.register(SavedJob)
class SavedJobAdmin(admin.ModelAdmin):
    list_display = ('candidate', 'job', 'saved_at')
    list_filter = ('saved_at',)
    search_fields = ('candidate__username', 'job__title', 'job__company_name')
    readonly_fields = ('saved_at',)


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ('application', 'scheduled_date', 'scheduled_time', 'interview_type', 'status', 'created_at')
    list_filter = ('interview_type', 'status', 'scheduled_date')
    search_fields = ('application__candidate__username', 'application__job__title', 'location')
    readonly_fields = ('created_at',)
