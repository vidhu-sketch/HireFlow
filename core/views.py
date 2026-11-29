"""
Views for HireFlow (Homepage, Authentication, Jobs, and Role-Based Dashboards).
"""

import json

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.decorators import candidate_required, recruiter_required
from core.forms import (
    ApplicationForm,
    ApplicationStatusForm,
    CandidateProfileForm,
    CandidateRegistrationForm,
    InterviewForm,
    JobForm,
    LoginForm,
    RecruiterProfileForm,
    RecruiterRegistrationForm,
)
from core.live_jobs import sync_remotive_jobs
from core.models import Application, Interview, Job, Profile, SavedJob


def _safe_redirect(request, next_url, fallback_name, *fallback_args):
    """Redirect to next_url only if it belongs to this host; otherwise use fallback."""
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect(fallback_name, *fallback_args)


def _get_candidate_job_sets(user):
    """Return sets of saved and applied job IDs for an authenticated Candidate."""
    if user.is_authenticated and hasattr(user, 'profile') and user.profile.is_candidate():
        saved_ids = set(SavedJob.objects.filter(candidate=user).values_list('job_id', flat=True))
        applied_ids = set(Application.objects.filter(candidate=user).values_list('job_id', flat=True))
        return saved_ids, applied_ids
    return set(), set()


POPULAR_CATEGORIES = [
    {'name': 'Software Development', 'icon': 'bi-code-slash'},
    {'name': 'Data Science', 'icon': 'bi-bar-chart-line'},
    {'name': 'AI / Machine Learning', 'icon': 'bi-cpu'},
    {'name': 'DevOps', 'icon': 'bi-hdd-network'},
    {'name': 'UI / UX', 'icon': 'bi-palette'},
    {'name': 'Testing / QA', 'icon': 'bi-shield-check'},
    {'name': 'Business', 'icon': 'bi-briefcase'},
    {'name': 'Other', 'icon': 'bi-grid'},
]


def home(request):
    """Render the public HireFlow homepage using real database records."""
    active_jobs = Job.objects.filter(is_active=True).order_by('-created_at')
    saved_job_ids, applied_job_ids = _get_candidate_job_sets(request.user)
    context = {
        'categories': POPULAR_CATEGORIES,
        'featured_jobs': active_jobs[:3],
        'latest_jobs': active_jobs[:6],
        'total_jobs_count': active_jobs.count(),
        'total_companies_count': Profile.objects.filter(role=Profile.ROLE_RECRUITER).count(),
        'total_candidates_count': Profile.objects.filter(role=Profile.ROLE_CANDIDATE).count(),
        'saved_job_ids': saved_job_ids,
        'applied_job_ids': applied_job_ids,
    }
    return render(request, 'core/home.html', context)


def job_list(request):
    """
    Search, filter, and paginate active job listings using Django ORM.
    """
    jobs_queryset = Job.objects.filter(is_active=True).order_by('-created_at')

    query = request.GET.get('q', '').strip()
    location = request.GET.get('location', '').strip()
    category = request.GET.get('category', '').strip()
    employment_type = request.GET.get('employment_type', '').strip()
    experience_level = request.GET.get('experience_level', '').strip()
    remote_type = request.GET.get('remote_type', '').strip()
    source = request.GET.get('source', '').strip()

    if query:
        jobs_queryset = jobs_queryset.filter(
            Q(title__icontains=query)
            | Q(company_name__icontains=query)
            | Q(skills_required__icontains=query)
            | Q(description__icontains=query)
        )

    if location:
        jobs_queryset = jobs_queryset.filter(location__icontains=location)

    if category:
        jobs_queryset = jobs_queryset.filter(category=category)

    if employment_type:
        jobs_queryset = jobs_queryset.filter(employment_type=employment_type)

    if experience_level:
        jobs_queryset = jobs_queryset.filter(experience_level=experience_level)

    if remote_type:
        jobs_queryset = jobs_queryset.filter(remote_type=remote_type)

    if source == 'live':
        jobs_queryset = jobs_queryset.filter(is_external=True)
    elif source == 'hireflow':
        jobs_queryset = jobs_queryset.filter(is_external=False)

    paginator = Paginator(jobs_queryset, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Keep active filter parameters when switching pagination pages
    query_params = request.GET.copy()
    query_params.pop('page', None)
    saved_job_ids, applied_job_ids = _get_candidate_job_sets(request.user)

    can_sync_live_jobs = (
        request.user.is_authenticated
        and (
            request.user.is_staff
            or (hasattr(request.user, 'profile') and request.user.profile.is_recruiter())
        )
    )

    context = {
        'jobs': page_obj,
        'page_obj': page_obj,
        'total_results': paginator.count,
        'query': query,
        'location': location,
        'selected_category': category,
        'selected_employment_type': employment_type,
        'selected_experience_level': experience_level,
        'selected_remote_type': remote_type,
        'selected_source': source,
        'category_choices': Job.CATEGORY_CHOICES,
        'employment_type_choices': Job.EMPLOYMENT_TYPE_CHOICES,
        'experience_level_choices': Job.EXPERIENCE_LEVEL_CHOICES,
        'remote_type_choices': Job.REMOTE_TYPE_CHOICES,
        'filter_querystring': query_params.urlencode(),
        'saved_job_ids': saved_job_ids,
        'applied_job_ids': applied_job_ids,
        'can_sync_live_jobs': can_sync_live_jobs,
    }
    return render(request, 'core/job_list.html', context)


def _build_google_job_schema(job):
    """Build Google Jobs JobPosting JSON-LD structured data for SEO indexing."""
    employment_map = {
        'Full-time': 'FULL_TIME',
        'Part-time': 'PART_TIME',
        'Contract': 'CONTRACTOR',
        'Internship': 'INTERN',
    }
    schema = {
        '@context': 'https://schema.org/',
        '@type': 'JobPosting',
        'title': job.title,
        'description': job.description,
        'datePosted': job.created_at.date().isoformat(),
        'validThrough': job.deadline.isoformat(),
        'employmentType': employment_map.get(job.employment_type, 'FULL_TIME'),
        'hiringOrganization': {
            '@type': 'Organization',
            'name': job.company_name,
        },
        'jobLocation': {
            '@type': 'Place',
            'address': {
                '@type': 'PostalAddress',
                'addressLocality': job.location,
            },
        },
    }
    if job.remote_type == 'Remote':
        schema['jobLocationType'] = 'TELECOMMUTE'

    return json.dumps(schema).replace('</', '<\\/')


@login_required
@require_POST
def refresh_live_jobs(request):
    """Allow Recruiters or Staff to fetch the latest live jobs from Remotive."""
    is_allowed = request.user.is_staff or (
        hasattr(request.user, 'profile') and request.user.profile.is_recruiter()
    )
    if not is_allowed:
        return render(
            request,
            'core/403.html',
            {'denied_message': 'Only Recruiters or Admins can refresh the live job feed.'},
            status=403,
        )

    try:
        created, updated = sync_remotive_jobs(limit=20)
        messages.success(
            request,
            f'Live jobs synced from Remotive: {created} new, {updated} updated.',
        )
    except Exception:
        messages.error(
            request,
            'Could not reach the live job feed right now. Please try again shortly.',
        )

    return redirect('job_list')


def job_detail(request, pk):
    """Display full details for a single job posting."""
    job = get_object_or_404(Job, pk=pk)

    # Non-owners should not view inactive jobs as open public postings
    is_owner = request.user.is_authenticated and job.recruiter == request.user
    if not job.is_active and not is_owner:
        messages.warning(request, 'This job posting is no longer active.')
        return redirect('job_list')

    is_candidate = (
        request.user.is_authenticated
        and hasattr(request.user, 'profile')
        and request.user.profile.is_candidate()
    )
    is_recruiter = (
        request.user.is_authenticated
        and hasattr(request.user, 'profile')
        and request.user.profile.is_recruiter()
    )

    existing_application = None
    is_saved = False
    if is_candidate:
        existing_application = Application.objects.filter(candidate=request.user, job=job).first()
        is_saved = SavedJob.objects.filter(candidate=request.user, job=job).exists()

    context = {
        'job': job,
        'is_owner': is_owner,
        'is_candidate': is_candidate,
        'is_recruiter': is_recruiter,
        'existing_application': existing_application,
        'is_saved': is_saved,
        'job_schema_json': _build_google_job_schema(job),
    }
    return render(request, 'core/job_detail.html', context)


def _handle_registration(request, form_class, template_name, role_label):
    """Shared registration handler for Candidate and Recruiter sign-up views."""
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')

    if request.method == 'POST':
        form = form_class(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f'Your {role_label} account has been created! Please log in to continue.',
            )
            return redirect('login')
        messages.error(request, 'Please fix the highlighted errors below.')
    else:
        form = form_class()

    return render(request, template_name, {'form': form})


def candidate_register(request):
    """Handle Candidate account registration."""
    return _handle_registration(
        request,
        CandidateRegistrationForm,
        'registration/register_candidate.html',
        'Candidate',
    )


def recruiter_register(request):
    """Handle Recruiter account registration."""
    return _handle_registration(
        request,
        RecruiterRegistrationForm,
        'registration/register_recruiter.html',
        'Recruiter',
    )


def user_login(request):
    """Authenticate and log in a user, then redirect to their role dashboard."""
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')

    next_url = request.POST.get('next') or request.GET.get('next', '')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            display_name = user.get_full_name() or user.username
            messages.success(request, f'Welcome back, {display_name}!')

            return _safe_redirect(request, next_url, 'dashboard_redirect')
        messages.error(request, 'Invalid username or password. Please try again.')
    else:
        form = LoginForm(request)

    return render(request, 'registration/login.html', {'form': form, 'next': next_url})


@login_required
@require_POST
def user_logout(request):
    """Log out the current user safely via a POST request."""
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('home')


@login_required
def dashboard_redirect(request):
    """Send logged-in users to the dashboard matching their role."""
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if profile.is_recruiter():
        return redirect('recruiter_dashboard')
    return redirect('candidate_dashboard')


@candidate_required
def candidate_dashboard(request):
    """Candidate dashboard showing live application stats, saved jobs, and recommendations."""
    profile = request.user.profile
    applications = Application.objects.filter(candidate=request.user).select_related('job')
    saved_jobs = SavedJob.objects.filter(candidate=request.user).select_related('job')
    applied_job_ids = set(applications.values_list('job_id', flat=True))
    saved_job_ids = set(saved_jobs.values_list('job_id', flat=True))

    open_jobs = Job.objects.filter(
        is_active=True,
        deadline__gte=timezone.localdate(),
    ).exclude(id__in=applied_job_ids)

    # Match candidate's skills when available; otherwise show newest open jobs.
    skills_list = profile.get_skills_list()
    if skills_list:
        skill_query = Q()
        for skill in skills_list:
            skill_query |= Q(skills_required__icontains=skill) | Q(title__icontains=skill)
        recommended_jobs = open_jobs.filter(skill_query).order_by('-created_at')[:4]
        if not recommended_jobs.exists():
            recommended_jobs = open_jobs.order_by('-created_at')[:4]
    else:
        recommended_jobs = open_jobs.order_by('-created_at')[:4]

    upcoming_interviews = (
        Interview.objects.filter(
            application__candidate=request.user,
            status=Interview.STATUS_SCHEDULED,
            scheduled_date__gte=timezone.localdate(),
        )
        .select_related('application', 'application__job')
        .order_by('scheduled_date', 'scheduled_time')
    )

    context = {
        'profile': profile,
        'profile_completion': profile.get_completion_percentage(),
        'total_applications': applications.count(),
        'under_review_count': applications.filter(status=Application.STATUS_UNDER_REVIEW).count(),
        'shortlisted_count': applications.filter(status=Application.STATUS_SHORTLISTED).count(),
        'interview_count': upcoming_interviews.count(),
        'saved_jobs_count': saved_jobs.count(),
        'recent_applications': applications[:5],
        'recent_saved_jobs': saved_jobs[:4],
        'recommended_jobs': recommended_jobs,
        'upcoming_interviews': upcoming_interviews[:4],
        'saved_job_ids': saved_job_ids,
        'applied_job_ids': applied_job_ids,
    }
    return render(request, 'core/candidate_dashboard.html', context)


@candidate_required
def candidate_profile(request):
    """Allow a Candidate to view and update their profile and upload a PDF resume."""
    profile = request.user.profile
    if request.method == 'POST':
        form = CandidateProfileForm(
            request.POST,
            request.FILES,
            instance=profile,
            user=request.user,
        )
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated!')
            return redirect('candidate_profile')
        messages.error(request, 'Please fix the errors highlighted below.')
    else:
        form = CandidateProfileForm(instance=profile, user=request.user)

    return render(
        request,
        'core/candidate_profile.html',
        {
            'form': form,
            'profile': profile,
            'profile_completion': profile.get_completion_percentage(),
        },
    )


@candidate_required
def apply_for_job(request, pk):
    """Allow a Candidate to apply for an active, non-expired internal job once."""
    job = get_object_or_404(Job, pk=pk)

    if job.is_external:
        messages.info(
            request,
            f'This live job comes from {job.source_name}. Use the external apply link on the job page.',
        )
        return redirect('job_detail', pk=job.pk)

    if not job.is_active:
        messages.warning(request, 'You cannot apply to an inactive job.')
        return redirect('job_list')

    if job.is_expired():
        messages.error(request, 'The application deadline for this job has passed.')
        return redirect('job_detail', pk=job.pk)

    if Application.objects.filter(candidate=request.user, job=job).exists():
        messages.info(request, 'You have already applied for this job.')
        return redirect('job_detail', pk=job.pk)

    profile = request.user.profile
    if request.method == 'POST':
        form = ApplicationForm(request.POST, request.FILES, profile=profile)
        if form.is_valid():
            application = form.save(commit=False)
            application.candidate = request.user
            application.job = job
            if not application.resume and profile.resume:
                application.resume = profile.resume
            application.save()
            messages.success(
                request,
                f'Your application for "{job.title}" at {job.company_name} has been submitted!',
            )
            return redirect('candidate_applications')
        messages.error(request, 'Please fix the errors below before submitting.')
    else:
        form = ApplicationForm(profile=profile)

    return render(
        request,
        'core/apply_job.html',
        {'form': form, 'job': job, 'profile': profile},
    )


@candidate_required
def candidate_applications(request):
    """Display all applications submitted by the logged-in Candidate with status timelines."""
    applications = (
        Application.objects.filter(candidate=request.user)
        .select_related('job')
        .order_by('-applied_at')
    )
    return render(
        request,
        'core/candidate_applications.html',
        {
            'applications': applications,
            'timeline_steps': Application.TIMELINE_STEPS,
        },
    )


@candidate_required
@require_POST
def toggle_save_job(request, pk):
    """Save or remove a job from the Candidate's saved list via POST."""
    job = get_object_or_404(Job, pk=pk)
    saved_entry = SavedJob.objects.filter(candidate=request.user, job=job).first()

    if saved_entry:
        saved_entry.delete()
        messages.info(request, f'Removed "{job.title}" from saved jobs.')
    else:
        if not job.is_active:
            messages.warning(request, 'Inactive jobs cannot be saved.')
        else:
            SavedJob.objects.get_or_create(candidate=request.user, job=job)
            messages.success(request, f'Saved "{job.title}" to your list!')

    next_url = request.POST.get('next', '')
    return _safe_redirect(request, next_url, 'job_detail', job.pk)


@candidate_required
def saved_jobs_list(request):
    """List all jobs saved by the logged-in Candidate."""
    saved_jobs = (
        SavedJob.objects.filter(candidate=request.user)
        .select_related('job')
        .order_by('-saved_at')
    )
    applied_job_ids = set(
        Application.objects.filter(candidate=request.user).values_list('job_id', flat=True)
    )
    return render(
        request,
        'core/saved_jobs.html',
        {
            'saved_jobs': saved_jobs,
            'applied_job_ids': applied_job_ids,
        },
    )


@recruiter_required
def recruiter_dashboard(request):
    """Recruiter dashboard with real posted job and applicant statistics."""
    profile = request.user.profile
    my_jobs = (
        Job.objects.filter(recruiter=request.user)
        .annotate(applicant_count=Count('applications'))
        .order_by('-created_at')
    )
    my_applications = (
        Application.objects.filter(job__recruiter=request.user)
        .select_related('job', 'candidate', 'candidate__profile')
        .order_by('-applied_at')
    )

    status_breakdown = [
        {
            'label': label,
            'count': my_applications.filter(status=value).count(),
        }
        for value, label in Application.STATUS_CHOICES
    ]

    context = {
        'profile': profile,
        'total_jobs_count': my_jobs.count(),
        'active_jobs_count': my_jobs.filter(is_active=True).count(),
        'total_applicants_count': my_applications.count(),
        'shortlisted_count': my_applications.filter(status=Application.STATUS_SHORTLISTED).count(),
        'interviews_count': my_applications.filter(status=Application.STATUS_INTERVIEW).count(),
        'selected_count': my_applications.filter(status=Application.STATUS_SELECTED).count(),
        'recent_jobs': my_jobs[:5],
        'recent_applicants': my_applications[:5],
        'status_breakdown': status_breakdown,
    }
    return render(request, 'core/recruiter_dashboard.html', context)


def _get_recruiter_job_or_403(request, pk):
    """
    Fetch a Job by ID and verify the current recruiter owns it.
    Returns (job, None) if allowed, or (None, 403 HttpResponse) if not the owner.
    """
    job = get_object_or_404(Job, pk=pk)
    if job.recruiter != request.user:
        return None, render(
            request,
            'core/403.html',
            {'denied_message': 'You can only manage jobs that you created.'},
            status=403,
        )
    return job, None


def _get_recruiter_application_or_403(request, pk):
    """
    Fetch an Application by ID and verify its job belongs to the current recruiter.
    """
    application = get_object_or_404(
        Application.objects.select_related('job', 'candidate', 'candidate__profile'),
        pk=pk,
    )
    if application.job.recruiter != request.user:
        return None, render(
            request,
            'core/403.html',
            {'denied_message': 'You can only manage applicants for your own job postings.'},
            status=403,
        )
    return application, None


@recruiter_required
def recruiter_jobs(request):
    """List all jobs created by the logged-in recruiter with applicant counts."""
    jobs = (
        Job.objects.filter(recruiter=request.user)
        .annotate(applicant_count=Count('applications'))
        .order_by('-created_at')
    )
    return render(request, 'core/recruiter_jobs.html', {'jobs': jobs})


@recruiter_required
def recruiter_profile(request):
    """Allow a Recruiter to update their name, company profile, and image."""
    profile = request.user.profile
    if request.method == 'POST':
        form = RecruiterProfileForm(
            request.POST,
            request.FILES,
            instance=profile,
            user=request.user,
        )
        if form.is_valid():
            form.save()
            messages.success(request, 'Your company profile has been updated!')
            return redirect('recruiter_profile')
        messages.error(request, 'Please fix the errors highlighted below.')
    else:
        form = RecruiterProfileForm(instance=profile, user=request.user)

    return render(
        request,
        'core/recruiter_profile.html',
        {'form': form, 'profile': profile},
    )


def _render_applicants_list(request, selected_job=None):
    """Shared view helper for viewing applicants across all or one recruiter job."""
    my_jobs = Job.objects.filter(recruiter=request.user).order_by('-created_at')
    applications = (
        Application.objects.filter(job__recruiter=request.user)
        .select_related('job', 'candidate', 'candidate__profile')
        .order_by('-applied_at')
    )

    job_filter_id = str(selected_job.pk) if selected_job else request.GET.get('job', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if job_filter_id.isdigit():
        applications = applications.filter(job_id=int(job_filter_id))
    if status_filter:
        applications = applications.filter(status=status_filter)

    return render(
        request,
        'core/recruiter_applicants.html',
        {
            'applications': applications,
            'my_jobs': my_jobs,
            'selected_job': selected_job,
            'selected_job_id': job_filter_id,
            'selected_status': status_filter,
            'status_choices': Application.STATUS_CHOICES,
        },
    )


@recruiter_required
def recruiter_applicants(request):
    """View and filter all applicants across the recruiter's job postings."""
    return _render_applicants_list(request)


@recruiter_required
def job_applicants(request, pk):
    """View applicants for a single job owned by the logged-in recruiter."""
    job, forbidden_response = _get_recruiter_job_or_403(request, pk)
    if forbidden_response:
        return forbidden_response
    return _render_applicants_list(request, selected_job=job)


@recruiter_required
def applicant_detail(request, pk):
    """View a single applicant's profile, resume, cover letter, and interviews."""
    application, forbidden_response = _get_recruiter_application_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    status_form = ApplicationStatusForm(instance=application)
    interviews = application.interviews.all().order_by('scheduled_date', 'scheduled_time')
    return render(
        request,
        'core/applicant_detail.html',
        {
            'application': application,
            'candidate_profile': application.candidate.profile,
            'status_form': status_form,
            'status_choices': Application.STATUS_CHOICES,
            'interviews': interviews,
        },
    )


@recruiter_required
@require_POST
def update_application_status(request, pk):
    """Update an application's status for a job owned by the current recruiter."""
    application, forbidden_response = _get_recruiter_application_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    form = ApplicationStatusForm(request.POST, instance=application)
    if form.is_valid():
        form.save()
        messages.success(
            request,
            f'Updated {application.candidate.get_full_name() or application.candidate.username}\'s status to "{application.status}".',
        )
    else:
        messages.error(request, 'Invalid application status selected.')

    next_url = request.POST.get('next', '')
    return _safe_redirect(request, next_url, 'applicant_detail', application.pk)


@recruiter_required
def job_create(request):
    """Allow a recruiter to post a new job opening."""
    if request.method == 'POST':
        form = JobForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.recruiter = request.user
            job.save()
            messages.success(request, f'Job "{job.title}" has been posted!')
            return redirect('recruiter_jobs')
        messages.error(request, 'Please correct the errors below before posting.')
    else:
        initial_data = {
            'company_name': request.user.profile.company_name,
            'location': request.user.profile.location,
        }
        form = JobForm(initial=initial_data)

    return render(
        request,
        'core/job_form.html',
        {'form': form, 'is_edit': False},
    )


@recruiter_required
def job_edit(request, pk):
    """Allow a recruiter to edit one of their own job postings."""
    job, forbidden_response = _get_recruiter_job_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    if request.method == 'POST':
        form = JobForm(request.POST, instance=job)
        if form.is_valid():
            form.save()
            messages.success(request, f'Job "{job.title}" has been updated!')
            return redirect('recruiter_jobs')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = JobForm(instance=job)

    return render(
        request,
        'core/job_form.html',
        {'form': form, 'job': job, 'is_edit': True},
    )


@recruiter_required
@require_POST
def job_delete(request, pk):
    """Delete a job owned by the current recruiter via POST."""
    job, forbidden_response = _get_recruiter_job_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    title = job.title
    job.delete()
    messages.success(request, f'Job "{title}" has been deleted.')
    return redirect('recruiter_jobs')


@recruiter_required
@require_POST
def job_toggle_active(request, pk):
    """Activate or deactivate a job owned by the current recruiter via POST."""
    job, forbidden_response = _get_recruiter_job_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    job.is_active = not job.is_active
    job.save()
    status_word = 'activated' if job.is_active else 'deactivated'
    messages.success(request, f'Job "{job.title}" has been {status_word}.')
    return redirect('recruiter_jobs')


def _get_recruiter_interview_or_403(request, pk):
    """
    Fetch an Interview by ID and verify its job belongs to the current recruiter.
    """
    interview = get_object_or_404(
        Interview.objects.select_related('application', 'application__job', 'application__candidate'),
        pk=pk,
    )
    if interview.application.job.recruiter != request.user:
        return None, render(
            request,
            'core/403.html',
            {'denied_message': 'You can only manage interviews for your own job postings.'},
            status=403,
        )
    return interview, None


@recruiter_required
def recruiter_interviews(request):
    """List all interviews scheduled across the logged-in recruiter's jobs."""
    interviews = (
        Interview.objects.filter(application__job__recruiter=request.user)
        .select_related('application', 'application__job', 'application__candidate')
        .order_by('scheduled_date', 'scheduled_time')
    )
    status_filter = request.GET.get('status', '').strip()
    if status_filter:
        interviews = interviews.filter(status=status_filter)

    return render(
        request,
        'core/recruiter_interviews.html',
        {
            'interviews': interviews,
            'selected_status': status_filter,
            'status_choices': Interview.STATUS_CHOICES,
        },
    )


@recruiter_required
def schedule_interview(request, pk):
    """Schedule a new interview for a specific job application."""
    application, forbidden_response = _get_recruiter_application_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    if request.method == 'POST':
        form = InterviewForm(request.POST)
        if form.is_valid():
            interview = form.save(commit=False)
            interview.application = application
            interview.status = Interview.STATUS_SCHEDULED
            interview.save()

            # Move the application into Interview stage if not finalized yet
            if application.status not in (Application.STATUS_SELECTED, Application.STATUS_REJECTED):
                application.status = Application.STATUS_INTERVIEW
                application.save()

            messages.success(request, 'Interview scheduled successfully!')
            return redirect('applicant_detail', pk=application.pk)
        messages.error(request, 'Please fix the errors highlighted below.')
    else:
        form = InterviewForm(initial={'location': application.job.location})

    return render(
        request,
        'core/interview_form.html',
        {
            'form': form,
            'application': application,
            'is_edit': False,
        },
    )


@recruiter_required
def edit_interview(request, pk):
    """Update an existing scheduled interview owned by the current recruiter."""
    interview, forbidden_response = _get_recruiter_interview_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    if request.method == 'POST':
        form = InterviewForm(request.POST, instance=interview)
        if form.is_valid():
            form.save()
            messages.success(request, 'Interview details updated!')
            return redirect('recruiter_interviews')
        messages.error(request, 'Please fix the errors highlighted below.')
    else:
        form = InterviewForm(instance=interview)

    return render(
        request,
        'core/interview_form.html',
        {
            'form': form,
            'interview': interview,
            'application': interview.application,
            'is_edit': True,
        },
    )


@recruiter_required
@require_POST
def cancel_interview(request, pk):
    """Cancel an interview owned by the current recruiter via POST."""
    interview, forbidden_response = _get_recruiter_interview_or_403(request, pk)
    if forbidden_response:
        return forbidden_response

    interview.status = Interview.STATUS_CANCELLED
    interview.save()
    messages.info(request, 'Interview has been cancelled.')

    next_url = request.POST.get('next', '')
    return _safe_redirect(request, next_url, 'recruiter_interviews')


@candidate_required
def candidate_interviews(request):
    """Display all interviews belonging to the logged-in Candidate."""
    interviews = (
        Interview.objects.filter(application__candidate=request.user)
        .select_related('application', 'application__job')
        .order_by('scheduled_date', 'scheduled_time')
    )
    today = timezone.localdate()
    upcoming_interviews = interviews.filter(
        status=Interview.STATUS_SCHEDULED,
        scheduled_date__gte=today,
    )
    return render(
        request,
        'core/candidate_interviews.html',
        {
            'interviews': interviews,
            'upcoming_interviews': upcoming_interviews,
        },
    )
