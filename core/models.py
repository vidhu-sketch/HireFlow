"""
Database models for HireFlow.
"""

from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone


def split_comma_list(text):
    """Split a comma-separated string into a clean list of non-empty items."""
    if not text:
        return []
    return [item.strip() for item in text.split(',') if item.strip()]


class Profile(models.Model):
    """
    Extends Django's built-in User model with a OneToOne relationship.
    Both Candidates and Recruiters share this Profile table in MySQL.
    """

    ROLE_CANDIDATE = 'Candidate'
    ROLE_RECRUITER = 'Recruiter'
    ROLE_CHOICES = [
        (ROLE_CANDIDATE, 'Candidate'),
        (ROLE_RECRUITER, 'Recruiter'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_CANDIDATE,
    )

    # Common contact & profile fields
    phone = models.CharField(max_length=20, blank=True)
    location = models.CharField(max_length=120, blank=True)
    profile_image = models.ImageField(
        upload_to='profile_images/',
        blank=True,
        null=True,
    )
    bio = models.TextField(blank=True)

    # Candidate-specific fields
    skills = models.CharField(
        max_length=500,
        blank=True,
        help_text='Comma-separated skills, e.g., Python, Django, MySQL',
    )
    resume = models.FileField(
        upload_to='resumes/',
        blank=True,
        null=True,
    )

    # Recruiter-specific company fields
    company_name = models.CharField(max_length=150, blank=True)
    company_website = models.URLField(blank=True)
    company_description = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} ({self.role})'

    def is_candidate(self):
        """Return True if this user has the Candidate role."""
        return self.role == self.ROLE_CANDIDATE

    def is_recruiter(self):
        """Return True if this user has the Recruiter role."""
        return self.role == self.ROLE_RECRUITER

    def get_skills_list(self):
        """Split the comma-separated skills string into a clean list."""
        return split_comma_list(self.skills)

    def get_completion_percentage(self):
        """Calculate Candidate profile completion percentage from key fields."""
        checks = [
            bool(self.user.first_name and self.user.last_name),
            bool(self.user.email),
            bool(self.phone),
            bool(self.location),
            bool(self.bio),
            bool(self.skills),
            bool(self.resume),
            bool(self.profile_image),
        ]
        completed = sum(1 for item in checks if item)
        return int((completed / len(checks)) * 100)


class Job(models.Model):
    """
    Represents a job opening posted by a Recruiter.
    Connected to Django's User model via a ForeignKey (many jobs -> one recruiter).
    """

    CATEGORY_CHOICES = [
        ('Software Development', 'Software Development'),
        ('Data Science', 'Data Science'),
        ('AI / Machine Learning', 'AI / Machine Learning'),
        ('DevOps', 'DevOps'),
        ('UI / UX', 'UI / UX'),
        ('Testing / QA', 'Testing / QA'),
        ('Business', 'Business'),
        ('Other', 'Other'),
    ]

    EMPLOYMENT_TYPE_CHOICES = [
        ('Full-time', 'Full-time'),
        ('Part-time', 'Part-time'),
        ('Internship', 'Internship'),
        ('Contract', 'Contract'),
    ]

    EXPERIENCE_LEVEL_CHOICES = [
        ('Fresher / Entry Level', 'Fresher / Entry Level'),
        ('Mid Level (2-4 years)', 'Mid Level (2-4 years)'),
        ('Senior Level (5+ years)', 'Senior Level (5+ years)'),
        ('Lead / Manager', 'Lead / Manager'),
    ]

    REMOTE_TYPE_CHOICES = [
        ('On-site', 'On-site'),
        ('Hybrid', 'Hybrid'),
        ('Remote', 'Remote'),
    ]

    title = models.CharField(max_length=255)
    company_name = models.CharField(max_length=200)
    recruiter = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='posted_jobs',
        null=True,
        blank=True,
    )
    location = models.CharField(max_length=255)
    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        default='Software Development',
    )
    employment_type = models.CharField(
        max_length=30,
        choices=EMPLOYMENT_TYPE_CHOICES,
        default='Full-time',
    )
    experience_level = models.CharField(
        max_length=50,
        choices=EXPERIENCE_LEVEL_CHOICES,
        default='Fresher / Entry Level',
    )
    remote_type = models.CharField(
        max_length=20,
        choices=REMOTE_TYPE_CHOICES,
        default='On-site',
    )
    salary_min = models.PositiveIntegerField(blank=True, null=True)
    salary_max = models.PositiveIntegerField(blank=True, null=True)
    salary_text = models.CharField(max_length=120, blank=True)
    description = models.TextField()
    responsibilities = models.TextField()
    requirements = models.TextField()
    skills_required = models.CharField(
        max_length=500,
        help_text='Comma-separated skills, e.g., Python, Django, MySQL',
    )
    deadline = models.DateField()
    is_active = models.BooleanField(default=True)
    is_external = models.BooleanField(default=False)
    source_name = models.CharField(max_length=50, blank=True)
    external_id = models.CharField(max_length=100, blank=True, db_index=True)
    external_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} at {self.company_name}'

    def is_expired(self):
        """Return True if the application deadline has already passed."""
        return timezone.localdate() > self.deadline

    def is_open_for_applications(self):
        """Return True when the job is active and before its deadline."""
        return self.is_active and not self.is_expired()

    def get_skills_list(self):
        """Split comma-separated required skills into a clean list."""
        return split_comma_list(self.skills_required)

    def get_salary_display(self):
        """Return a readable salary range string."""
        if self.salary_min and self.salary_max:
            return f'{self.salary_min:,} - {self.salary_max:,}'
        if self.salary_min:
            return f'From {self.salary_min:,}'
        if self.salary_max:
            return f'Up to {self.salary_max:,}'
        if self.salary_text:
            return self.salary_text
        return 'Not disclosed'


class Application(models.Model):
    """
    Represents a Candidate's job application.
    Links one Candidate (User) and one Job with a unique constraint so
    a candidate cannot apply to the same job twice.
    """

    STATUS_APPLIED = 'Applied'
    STATUS_UNDER_REVIEW = 'Under Review'
    STATUS_SHORTLISTED = 'Shortlisted'
    STATUS_INTERVIEW = 'Interview'
    STATUS_SELECTED = 'Selected'
    STATUS_REJECTED = 'Rejected'

    STATUS_CHOICES = [
        (STATUS_APPLIED, 'Applied'),
        (STATUS_UNDER_REVIEW, 'Under Review'),
        (STATUS_SHORTLISTED, 'Shortlisted'),
        (STATUS_INTERVIEW, 'Interview'),
        (STATUS_SELECTED, 'Selected'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    TIMELINE_STEPS = [
        STATUS_APPLIED,
        STATUS_UNDER_REVIEW,
        STATUS_SHORTLISTED,
        STATUS_INTERVIEW,
        STATUS_SELECTED,
    ]

    candidate = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='applications',
    )
    job = models.ForeignKey(
        Job,
        on_delete=models.CASCADE,
        related_name='applications',
    )
    resume = models.FileField(
        upload_to='application_resumes/',
        blank=True,
        null=True,
    )
    cover_letter = models.TextField(blank=True)
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default=STATUS_APPLIED,
    )
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-applied_at']
        constraints = [
            models.UniqueConstraint(
                fields=['candidate', 'job'],
                name='unique_candidate_job_application',
            )
        ]

    def __str__(self):
        return f'{self.candidate.username} -> {self.job.title} ({self.status})'

    def get_timeline_step(self):
        """Return 0-based index along TIMELINE_STEPS, or -1 if Rejected."""
        if self.status in self.TIMELINE_STEPS:
            return self.TIMELINE_STEPS.index(self.status)
        return -1


class SavedJob(models.Model):
    """
    Stores jobs bookmarked by a Candidate.
    Unique constraint prevents duplicate saved entries in MySQL.
    """

    candidate = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='saved_jobs',
    )
    job = models.ForeignKey(
        Job,
        on_delete=models.CASCADE,
        related_name='saved_by',
    )
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-saved_at']
        constraints = [
            models.UniqueConstraint(
                fields=['candidate', 'job'],
                name='unique_candidate_saved_job',
            )
        ]

    def __str__(self):
        return f'{self.candidate.username} saved {self.job.title}'


class Interview(models.Model):
    """
    Represents a scheduled interview for a Candidate's job Application.
    """

    TYPE_ONLINE = 'Online'
    TYPE_IN_PERSON = 'In-person'
    TYPE_CHOICES = [
        (TYPE_ONLINE, 'Online'),
        (TYPE_IN_PERSON, 'In-person'),
    ]

    STATUS_SCHEDULED = 'Scheduled'
    STATUS_COMPLETED = 'Completed'
    STATUS_CANCELLED = 'Cancelled'
    STATUS_CHOICES = [
        (STATUS_SCHEDULED, 'Scheduled'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name='interviews',
    )
    scheduled_date = models.DateField()
    scheduled_time = models.TimeField()
    interview_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default=TYPE_ONLINE,
    )
    meeting_link = models.URLField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_SCHEDULED,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['scheduled_date', 'scheduled_time']

    def __str__(self):
        return f'Interview for {self.application.candidate.username} - {self.application.job.title} ({self.scheduled_date})'


@receiver(post_save, sender=User)
def ensure_user_profile(sender, instance, created, **kwargs):
    """
    Automatically create a Profile row whenever a new User is created
    (including admin/superuser accounts created from the terminal).
    """
    if created:
        Profile.objects.get_or_create(user=instance)
