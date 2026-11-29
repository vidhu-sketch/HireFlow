"""
Django forms for HireFlow authentication and user registration.
"""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.files.uploadedfile import UploadedFile
from django.utils import timezone
from core.models import Application, Interview, Job, Profile


def validate_pdf_file(uploaded_file, max_mb=5):
    """Validate that an uploaded resume is a non-empty PDF under max_mb."""
    if not isinstance(uploaded_file, UploadedFile):
        return uploaded_file

    filename = (uploaded_file.name or '').lower()
    if not filename.endswith('.pdf'):
        raise forms.ValidationError('Only PDF files (.pdf) are allowed for resumes.')

    allowed_types = {'application/pdf', 'application/x-pdf', 'application/octet-stream'}
    content_type = getattr(uploaded_file, 'content_type', '')
    if content_type and content_type not in allowed_types:
        raise forms.ValidationError('Invalid file type. Please upload a valid PDF document.')

    max_bytes = max_mb * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise forms.ValidationError(f'Resume file size must be {max_mb} MB or smaller.')
    if uploaded_file.size == 0:
        raise forms.ValidationError('Uploaded PDF file appears to be empty.')

    # Verify the file starts with the standard PDF signature (%PDF)
    header = uploaded_file.read(4)
    uploaded_file.seek(0)
    if header != b'%PDF':
        raise forms.ValidationError('Invalid PDF content. Please upload a genuine PDF file.')

    return uploaded_file


def validate_image_file(uploaded_file, max_mb=2):
    """Validate that an uploaded profile image is a supported image under max_mb."""
    if not isinstance(uploaded_file, UploadedFile):
        return uploaded_file

    filename = (uploaded_file.name or '').lower()
    if not filename.endswith(('.jpg', '.jpeg', '.png', '.webp')):
        raise forms.ValidationError('Please upload a JPG, PNG, or WEBP image.')

    max_bytes = max_mb * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise forms.ValidationError(f'Image size must be {max_mb} MB or smaller.')

    return uploaded_file


def apply_bootstrap_classes(fields):
    """
    Add Bootstrap 5 form styling classes to every field in a form.
    """
    for field in fields.values():
        existing_classes = field.widget.attrs.get('class', '')
        if isinstance(field.widget, forms.Select):
            css_class = 'form-select'
        elif isinstance(field.widget, forms.CheckboxInput):
            css_class = 'form-check-input'
        else:
            css_class = 'form-control'

        field.widget.attrs['class'] = f'{existing_classes} {css_class}'.strip()


class BaseRegistrationForm(UserCreationForm):
    """
    Shared registration fields and validation for both Candidates and Recruiters.
    """

    first_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'Enter your first name'}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'Enter your last name'}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'placeholder': 'you@example.com'}),
    )
    phone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'e.g. +91 98765 43210'}),
    )
    location = forms.CharField(
        max_length=120,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'City, Country'}),
    )

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'phone',
            'location',
            'password1',
            'password2',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs['placeholder'] = 'Choose a username'
        self.fields['password1'].widget.attrs['placeholder'] = 'Create a strong password'
        self.fields['password2'].widget.attrs['placeholder'] = 'Confirm your password'
        apply_bootstrap_classes(self.fields)

    def clean_email(self):
        """Ensure each email address is registered only once."""
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email

    def save_with_role(self, role, commit=True, extra_profile_fields=None):
        """Save the User and update its linked Profile with role and extra fields."""
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['first_name'].strip()
        user.last_name = self.cleaned_data['last_name'].strip()
        user.email = self.cleaned_data['email'].strip().lower()

        if commit:
            user.save()
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.role = role
            profile.phone = self.cleaned_data.get('phone', '').strip()
            profile.location = self.cleaned_data.get('location', '').strip()

            if extra_profile_fields:
                for field_name, value in extra_profile_fields.items():
                    setattr(profile, field_name, value)

            profile.save()

        return user


class CandidateRegistrationForm(BaseRegistrationForm):
    """Registration form for Job Seekers (Candidates)."""

    def save(self, commit=True):
        return self.save_with_role(Profile.ROLE_CANDIDATE, commit=commit)


class RecruiterRegistrationForm(BaseRegistrationForm):
    """Registration form for Employers (Recruiters)."""

    company_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Acme Technologies'}),
    )
    company_website = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={'placeholder': 'https://company.com'}),
    )

    class Meta(BaseRegistrationForm.Meta):
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'company_name',
            'company_website',
            'phone',
            'location',
            'password1',
            'password2',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap_classes(self.fields)

    def save(self, commit=True):
        extra_fields = {
            'company_name': self.cleaned_data.get('company_name', '').strip(),
            'company_website': self.cleaned_data.get('company_website', '').strip(),
        }
        return self.save_with_role(
            Profile.ROLE_RECRUITER,
            commit=commit,
            extra_profile_fields=extra_fields,
        )


class LoginForm(AuthenticationForm):
    """Styled login form using Django's built-in AuthenticationForm."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs['placeholder'] = 'Enter your username'
        self.fields['password'].widget.attrs['placeholder'] = 'Enter your password'
        apply_bootstrap_classes(self.fields)


class JobForm(forms.ModelForm):
    """
    Form used by Recruiters to create and edit job openings.
    """

    class Meta:
        model = Job
        fields = (
            'title',
            'company_name',
            'location',
            'category',
            'employment_type',
            'experience_level',
            'remote_type',
            'salary_min',
            'salary_max',
            'deadline',
            'skills_required',
            'description',
            'responsibilities',
            'requirements',
            'is_active',
        )
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Junior Python / Django Developer'}),
            'company_name': forms.TextInput(attrs={'placeholder': 'e.g. Acme Technologies'}),
            'location': forms.TextInput(attrs={'placeholder': 'e.g. Bengaluru, India'}),
            'salary_min': forms.NumberInput(attrs={'placeholder': 'e.g. 400000', 'min': '0'}),
            'salary_max': forms.NumberInput(attrs={'placeholder': 'e.g. 700000', 'min': '0'}),
            'deadline': forms.DateInput(attrs={'type': 'date'}),
            'skills_required': forms.TextInput(attrs={'placeholder': 'Python, Django, MySQL, Bootstrap'}),
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Summarize the role and team...'}),
            'responsibilities': forms.Textarea(attrs={'rows': 4, 'placeholder': 'List key day-to-day responsibilities...'}),
            'requirements': forms.Textarea(attrs={'rows': 4, 'placeholder': 'List qualifications and experience...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap_classes(self.fields)

    def clean(self):
        cleaned_data = super().clean()
        salary_min = cleaned_data.get('salary_min')
        salary_max = cleaned_data.get('salary_max')
        deadline = cleaned_data.get('deadline')
        is_active = cleaned_data.get('is_active')

        if salary_min is not None and salary_max is not None and salary_max < salary_min:
            self.add_error('salary_max', 'Maximum salary cannot be lower than minimum salary.')

        # Require a non-past deadline when creating a job or keeping a job active.
        if deadline and (self.instance.pk is None or is_active):
            if deadline < timezone.localdate():
                self.add_error('deadline', 'Application deadline cannot be in the past.')

        return cleaned_data


class BaseProfileForm(forms.ModelForm):
    """
    Shared base form for updating User (name, email) and Profile image/email rules.
    """

    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=True)

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user')
        super().__init__(*args, **kwargs)
        self.fields['first_name'].initial = self.user.first_name
        self.fields['last_name'].initial = self.user.last_name
        self.fields['email'].initial = self.user.email
        apply_bootstrap_classes(self.fields)

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError('Another account already uses this email address.')
        return email

    def clean_profile_image(self):
        return validate_image_file(self.cleaned_data.get('profile_image'))

    def save(self, commit=True):
        profile = super().save(commit=False)
        self.user.first_name = self.cleaned_data['first_name'].strip()
        self.user.last_name = self.cleaned_data['last_name'].strip()
        self.user.email = self.cleaned_data['email'].strip().lower()
        if commit:
            self.user.save()
            profile.save()
        return profile


class CandidateProfileForm(BaseProfileForm):
    """
    Allows Candidates to update their personal details, skills, photo, and PDF resume.
    """

    class Meta:
        model = Profile
        fields = ('phone', 'location', 'profile_image', 'bio', 'skills', 'resume')
        widgets = {
            'phone': forms.TextInput(attrs={'placeholder': '+91 98765 43210'}),
            'location': forms.TextInput(attrs={'placeholder': 'Bengaluru, India'}),
            'bio': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Tell recruiters about your background and career goals...'}),
            'skills': forms.TextInput(attrs={'placeholder': 'Python, Django, MySQL, HTML, CSS, JavaScript'}),
            'profile_image': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
            'resume': forms.ClearableFileInput(attrs={'accept': '.pdf,application/pdf'}),
        }

    def clean_resume(self):
        return validate_pdf_file(self.cleaned_data.get('resume'))


class RecruiterProfileForm(BaseProfileForm):
    """
    Allows Recruiters to update their name, company details, contact info, and logo/image.
    """

    class Meta:
        model = Profile
        fields = (
            'company_name',
            'company_website',
            'company_description',
            'phone',
            'location',
            'profile_image',
        )
        widgets = {
            'company_name': forms.TextInput(attrs={'placeholder': 'e.g. Acme Technologies'}),
            'company_website': forms.URLInput(attrs={'placeholder': 'https://company.com'}),
            'company_description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Describe your company culture, mission, and team...'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 98765 43210'}),
            'location': forms.TextInput(attrs={'placeholder': 'Hyderabad, India'}),
            'profile_image': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }

    def clean_company_name(self):
        company_name = self.cleaned_data.get('company_name', '').strip()
        if not company_name:
            raise forms.ValidationError('Company name is required for recruiter accounts.')
        return company_name


class ApplicationForm(forms.ModelForm):
    """
    Form for Candidates to submit a job application with a PDF resume and cover letter.
    """

    class Meta:
        model = Application
        fields = ('resume', 'cover_letter')
        widgets = {
            'resume': forms.FileInput(attrs={'accept': '.pdf,application/pdf'}),
            'cover_letter': forms.Textarea(
                attrs={
                    'rows': 5,
                    'placeholder': 'Briefly explain why you are a great fit for this role...',
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        self.profile = kwargs.pop('profile', None)
        super().__init__(*args, **kwargs)
        apply_bootstrap_classes(self.fields)

    def clean_resume(self):
        uploaded_resume = self.cleaned_data.get('resume')
        if uploaded_resume:
            return validate_pdf_file(uploaded_resume)
        if not (self.profile and self.profile.resume):
            raise forms.ValidationError('Please upload a PDF resume (or add one to your profile first).')
        return uploaded_resume


class ApplicationStatusForm(forms.ModelForm):
    """Form used by Recruiters to update an application's hiring status."""

    class Meta:
        model = Application
        fields = ('status',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap_classes(self.fields)


class InterviewForm(forms.ModelForm):
    """Form used by Recruiters to schedule or update an interview."""

    class Meta:
        model = Interview
        fields = (
            'scheduled_date',
            'scheduled_time',
            'interview_type',
            'meeting_link',
            'location',
            'notes',
            'status',
        )
        widgets = {
            'scheduled_date': forms.DateInput(attrs={'type': 'date'}),
            'scheduled_time': forms.TimeInput(attrs={'type': 'time'}),
            'meeting_link': forms.URLInput(attrs={'placeholder': 'https://meet.google.com/...'}),
            'location': forms.TextInput(attrs={'placeholder': 'Office address or room number'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Interview round details, topics, or instructions...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # New interviews always start as Scheduled; status can be edited later.
        if self.instance.pk is None:
            self.fields.pop('status', None)
        apply_bootstrap_classes(self.fields)

    def clean(self):
        cleaned_data = super().clean()
        interview_type = cleaned_data.get('interview_type')
        meeting_link = (cleaned_data.get('meeting_link') or '').strip()
        location = (cleaned_data.get('location') or '').strip()
        scheduled_date = cleaned_data.get('scheduled_date')
        status = cleaned_data.get('status', Interview.STATUS_SCHEDULED)

        if interview_type == Interview.TYPE_ONLINE and not meeting_link:
            self.add_error('meeting_link', 'Please provide a meeting link for an online interview.')

        if interview_type == Interview.TYPE_IN_PERSON and not location:
            self.add_error('location', 'Please provide an office location for an in-person interview.')

        if scheduled_date and (self.instance.pk is None or status == Interview.STATUS_SCHEDULED):
            if scheduled_date < timezone.localdate():
                self.add_error('scheduled_date', 'Interview date cannot be in the past.')

        return cleaned_data
