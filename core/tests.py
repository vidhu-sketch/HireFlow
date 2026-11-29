"""
Phase 1 tests for HireFlow authentication, registration, and role permissions.
"""

import json
import shutil
import tempfile
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.live_jobs import sync_remotive_jobs
from core.models import Application, Interview, Job, Profile, SavedJob


class Phase1AuthAndRoleTests(TestCase):
    """Verify registration, login, logout, homepage, and role-based access control."""

    def test_homepage_renders(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Find work that moves your career forward.')

    def test_candidate_registration_creates_candidate_profile(self):
        response = self.client.post(
            reverse('candidate_register'),
            {
                'username': 'candidate1',
                'first_name': 'Aarav',
                'last_name': 'Sharma',
                'email': 'aarav@example.com',
                'phone': '9876543210',
                'location': 'Bengaluru',
                'password1': 'StrongPass!123',
                'password2': 'StrongPass!123',
            },
        )
        self.assertRedirects(response, reverse('login'))
        user = User.objects.get(username='candidate1')
        self.assertEqual(user.profile.role, Profile.ROLE_CANDIDATE)
        self.assertEqual(user.profile.location, 'Bengaluru')

    def test_recruiter_registration_creates_recruiter_profile(self):
        response = self.client.post(
            reverse('recruiter_register'),
            {
                'username': 'recruiter1',
                'first_name': 'Priya',
                'last_name': 'Nair',
                'email': 'priya@acme.com',
                'company_name': 'Acme Tech',
                'company_website': 'https://acme.com',
                'phone': '9123456780',
                'location': 'Hyderabad',
                'password1': 'StrongPass!123',
                'password2': 'StrongPass!123',
            },
        )
        self.assertRedirects(response, reverse('login'))
        user = User.objects.get(username='recruiter1')
        self.assertEqual(user.profile.role, Profile.ROLE_RECRUITER)
        self.assertEqual(user.profile.company_name, 'Acme Tech')

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username='existing',
            email='taken@example.com',
            password='StrongPass!123',
        )
        response = self.client.post(
            reverse('candidate_register'),
            {
                'username': 'newuser',
                'first_name': 'Test',
                'last_name': 'User',
                'email': 'TAKEN@example.com',
                'password1': 'StrongPass!123',
                'password2': 'StrongPass!123',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_role_based_dashboard_permissions(self):
        candidate = User.objects.create_user(
            username='cand_user',
            email='cand@example.com',
            password='StrongPass!123',
        )
        candidate.profile.role = Profile.ROLE_CANDIDATE
        candidate.profile.save()

        recruiter = User.objects.create_user(
            username='rec_user',
            email='rec@example.com',
            password='StrongPass!123',
        )
        recruiter.profile.role = Profile.ROLE_RECRUITER
        recruiter.profile.company_name = 'HireCorp'
        recruiter.profile.save()

        # Candidate can open candidate dashboard, blocked from recruiter dashboard
        self.client.login(username='cand_user', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('candidate_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('recruiter_dashboard')).status_code, 403)
        self.client.logout()

        # Recruiter can open recruiter dashboard, blocked from candidate dashboard
        self.client.login(username='rec_user', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('recruiter_dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('candidate_dashboard')).status_code, 403)

    def test_logout_post_redirects_home(self):
        User.objects.create_user(
            username='logout_user',
            email='logout@example.com',
            password='StrongPass!123',
        )
        self.client.login(username='logout_user', password='StrongPass!123')
        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('home'))


class Phase2JobTests(TestCase):
    """Verify job creation, editing, deletion, ownership guards, search, and details."""

    def setUp(self):
        self.future_deadline = timezone.localdate() + timedelta(days=15)

        self.recruiter1 = User.objects.create_user(
            username='rec1',
            email='rec1@company.com',
            password='StrongPass!123',
        )
        self.recruiter1.profile.role = Profile.ROLE_RECRUITER
        self.recruiter1.profile.company_name = 'Alpha Corp'
        self.recruiter1.profile.save()

        self.recruiter2 = User.objects.create_user(
            username='rec2',
            email='rec2@company.com',
            password='StrongPass!123',
        )
        self.recruiter2.profile.role = Profile.ROLE_RECRUITER
        self.recruiter2.profile.company_name = 'Beta Corp'
        self.recruiter2.profile.save()

        self.candidate = User.objects.create_user(
            username='cand1',
            email='cand1@example.com',
            password='StrongPass!123',
        )
        self.candidate.profile.role = Profile.ROLE_CANDIDATE
        self.candidate.profile.save()

        self.job = Job.objects.create(
            title='Junior Django Developer',
            company_name='Alpha Corp',
            recruiter=self.recruiter1,
            location='Bengaluru',
            category='Software Development',
            employment_type='Full-time',
            experience_level='Fresher / Entry Level',
            remote_type='Hybrid',
            salary_min=500000,
            salary_max=800000,
            description='Build web backends with Django and MySQL.',
            responsibilities='Write clean views and models.',
            requirements='Python and SQL basics.',
            skills_required='Python, Django, MySQL',
            deadline=self.future_deadline,
            is_active=True,
        )

    def test_recruiter_can_create_edit_toggle_and_delete_job(self):
        self.client.login(username='rec1', password='StrongPass!123')

        create_response = self.client.post(
            reverse('job_create'),
            {
                'title': 'Data Analyst Intern',
                'company_name': 'Alpha Corp',
                'location': 'Remote',
                'category': 'Data Science',
                'employment_type': 'Internship',
                'experience_level': 'Fresher / Entry Level',
                'remote_type': 'Remote',
                'salary_min': 20000,
                'salary_max': 30000,
                'deadline': self.future_deadline.isoformat(),
                'skills_required': 'Python, SQL, Pandas',
                'description': 'Analyze hiring data.',
                'responsibilities': 'Prepare weekly dashboards.',
                'requirements': 'Strong SQL skills.',
                'is_active': 'on',
            },
        )
        self.assertRedirects(create_response, reverse('recruiter_jobs'))
        created_job = Job.objects.get(title='Data Analyst Intern')

        edit_response = self.client.post(
            reverse('job_edit', args=[created_job.pk]),
            {
                'title': 'Junior Data Analyst',
                'company_name': 'Alpha Corp',
                'location': 'Pune',
                'category': 'Data Science',
                'employment_type': 'Full-time',
                'experience_level': 'Fresher / Entry Level',
                'remote_type': 'On-site',
                'salary_min': 400000,
                'salary_max': 600000,
                'deadline': self.future_deadline.isoformat(),
                'skills_required': 'Python, SQL',
                'description': 'Analyze hiring data.',
                'responsibilities': 'Build reports.',
                'requirements': 'SQL and Python.',
                'is_active': 'on',
            },
        )
        self.assertRedirects(edit_response, reverse('recruiter_jobs'))
        created_job.refresh_from_db()
        self.assertEqual(created_job.title, 'Junior Data Analyst')

        toggle_response = self.client.post(reverse('job_toggle_active', args=[created_job.pk]))
        self.assertRedirects(toggle_response, reverse('recruiter_jobs'))
        created_job.refresh_from_db()
        self.assertFalse(created_job.is_active)

        delete_response = self.client.post(reverse('job_delete', args=[created_job.pk]))
        self.assertRedirects(delete_response, reverse('recruiter_jobs'))
        self.assertFalse(Job.objects.filter(pk=created_job.pk).exists())

    def test_ownership_and_role_restrictions_on_jobs(self):
        # Candidate cannot open job creation page
        self.client.login(username='cand1', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('job_create')).status_code, 403)
        self.client.logout()

        # Recruiter 2 cannot edit, toggle, or delete Recruiter 1's job
        self.client.login(username='rec2', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('job_edit', args=[self.job.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('job_toggle_active', args=[self.job.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('job_delete', args=[self.job.pk])).status_code, 403)
        self.assertTrue(Job.objects.filter(pk=self.job.pk).exists())

    def test_job_search_filters_and_detail_view(self):
        Job.objects.create(
            title='Inactive Hidden Role',
            company_name='Alpha Corp',
            recruiter=self.recruiter1,
            location='Delhi',
            category='DevOps',
            employment_type='Contract',
            experience_level='Senior Level (5+ years)',
            remote_type='Remote',
            description='Hidden job.',
            responsibilities='Maintain infra.',
            requirements='Docker.',
            skills_required='Linux',
            deadline=self.future_deadline,
            is_active=False,
        )

        # Search matching active job
        response = self.client.get(reverse('job_list'), {'q': 'Django', 'location': 'Bengaluru', 'remote_type': 'Hybrid'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Junior Django Developer')
        self.assertNotContains(response, 'Inactive Hidden Role')

        # Detail view
        detail_response = self.client.get(reverse('job_detail', args=[self.job.pk]))
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, 'Junior Django Developer')
        self.assertContains(detail_response, 'Django')

    def test_job_detail_shows_expired_notice_after_deadline(self):
        self.job.deadline = timezone.localdate() - timedelta(days=2)
        self.job.save()
        response = self.client.get(reverse('job_detail', args=[self.job.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Deadline Passed')


TEMP_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class Phase3CandidateTests(TestCase):
    """Verify candidate profile, PDF resume upload, applications, and saved jobs."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.future_deadline = timezone.localdate() + timedelta(days=10)
        self.recruiter = User.objects.create_user(
            username='rec_p3',
            email='rec_p3@company.com',
            password='StrongPass!123',
        )
        self.recruiter.profile.role = Profile.ROLE_RECRUITER
        self.recruiter.profile.company_name = 'NovaSoft'
        self.recruiter.profile.save()

        self.candidate1 = User.objects.create_user(
            username='cand_p3_1',
            first_name='Riya',
            last_name='Patel',
            email='riya@example.com',
            password='StrongPass!123',
        )
        self.candidate1.profile.role = Profile.ROLE_CANDIDATE
        self.candidate1.profile.save()

        self.candidate2 = User.objects.create_user(
            username='cand_p3_2',
            email='other_cand@example.com',
            password='StrongPass!123',
        )
        self.candidate2.profile.role = Profile.ROLE_CANDIDATE
        self.candidate2.profile.save()

        self.job = Job.objects.create(
            title='Backend Python Engineer',
            company_name='NovaSoft',
            recruiter=self.recruiter,
            location='Chennai',
            category='Software Development',
            employment_type='Full-time',
            experience_level='Fresher / Entry Level',
            remote_type='Hybrid',
            description='Develop APIs and web apps.',
            responsibilities='Write Django code.',
            requirements='Python and MySQL.',
            skills_required='Python, Django, MySQL',
            deadline=self.future_deadline,
            is_active=True,
        )

    def test_candidate_profile_update_and_resume_validation(self):
        self.client.login(username='cand_p3_1', password='StrongPass!123')

        # Reject non-PDF resume
        bad_file = SimpleUploadedFile('notes.txt', b'hello', content_type='text/plain')
        bad_response = self.client.post(
            reverse('candidate_profile'),
            {
                'first_name': 'Riya',
                'last_name': 'Patel',
                'email': 'riya@example.com',
                'phone': '9999988888',
                'location': 'Chennai',
                'bio': 'Fresher Python developer.',
                'skills': 'Python, Django, MySQL',
                'resume': bad_file,
            },
        )
        self.assertEqual(bad_response.status_code, 200)
        self.assertFalse(bool(self.candidate1.profile.resume))

        # Accept valid PDF resume
        good_pdf = SimpleUploadedFile('riya_resume.pdf', b'%PDF-1.4 sample', content_type='application/pdf')
        good_response = self.client.post(
            reverse('candidate_profile'),
            {
                'first_name': 'Riya',
                'last_name': 'Patel',
                'email': 'riya@example.com',
                'phone': '9999988888',
                'location': 'Chennai',
                'bio': 'Fresher Python developer.',
                'skills': 'Python, Django, MySQL',
                'resume': good_pdf,
            },
        )
        self.assertRedirects(good_response, reverse('candidate_profile'))
        self.candidate1.profile.refresh_from_db()
        self.assertTrue(bool(self.candidate1.profile.resume))
        self.assertEqual(self.candidate1.profile.skills, 'Python, Django, MySQL')

    def test_apply_for_job_and_prevent_duplicates_or_expired(self):
        self.client.login(username='cand_p3_1', password='StrongPass!123')
        pdf_file = SimpleUploadedFile('cv.pdf', b'%PDF-1.4 resume', content_type='application/pdf')

        response = self.client.post(
            reverse('apply_for_job', args=[self.job.pk]),
            {
                'resume': pdf_file,
                'cover_letter': 'Excited to contribute to NovaSoft.',
            },
        )
        self.assertRedirects(response, reverse('candidate_applications'))
        self.assertEqual(Application.objects.filter(candidate=self.candidate1, job=self.job).count(), 1)

        # Duplicate application should redirect back and not create a second record
        dup_response = self.client.post(
            reverse('apply_for_job', args=[self.job.pk]),
            {'cover_letter': 'Applying again'},
        )
        self.assertRedirects(dup_response, reverse('job_detail', args=[self.job.pk]))
        self.assertEqual(Application.objects.filter(candidate=self.candidate1, job=self.job).count(), 1)

        # Expired job cannot be applied to by another candidate
        self.client.logout()
        self.job.deadline = timezone.localdate() - timedelta(days=1)
        self.job.save()
        self.client.login(username='cand_p3_2', password='StrongPass!123')
        expired_resp = self.client.get(reverse('apply_for_job', args=[self.job.pk]))
        self.assertRedirects(expired_resp, reverse('job_detail', args=[self.job.pk]))
        self.assertFalse(Application.objects.filter(candidate=self.candidate2, job=self.job).exists())

    def test_recruiter_cannot_apply_to_job(self):
        self.client.login(username='rec_p3', password='StrongPass!123')
        response = self.client.get(reverse('apply_for_job', args=[self.job.pk]))
        self.assertEqual(response.status_code, 403)

    def test_save_and_remove_job_and_application_isolation(self):
        # Candidate 2 applies to the job; Candidate 1 must not see Candidate 2's application
        Application.objects.create(candidate=self.candidate2, job=self.job, cover_letter='Cand 2')

        self.client.login(username='cand_p3_1', password='StrongPass!123')
        save_resp = self.client.post(reverse('toggle_save_job', args=[self.job.pk]))
        self.assertRedirects(save_resp, reverse('job_detail', args=[self.job.pk]))
        self.assertEqual(SavedJob.objects.filter(candidate=self.candidate1, job=self.job).count(), 1)

        saved_list_resp = self.client.get(reverse('saved_jobs_list'))
        self.assertContains(saved_list_resp, 'Backend Python Engineer')

        # Toggling again removes it
        self.client.post(reverse('toggle_save_job', args=[self.job.pk]), follow=True)
        self.assertEqual(SavedJob.objects.filter(candidate=self.candidate1, job=self.job).count(), 0)

        # Candidate 1's application tracking page should not list Candidate 2's job application
        apps_resp = self.client.get(reverse('candidate_applications'))
        self.assertEqual(apps_resp.status_code, 200)
        self.assertEqual(apps_resp.context['applications'].count(), 0)
        self.assertContains(apps_resp, 'No Applications Yet')


class Phase4RecruiterTests(TestCase):
    """Verify recruiter dashboard stats, applicant management, status updates, and company profile."""

    def setUp(self):
        self.deadline = timezone.localdate() + timedelta(days=20)
        self.recruiter1 = User.objects.create_user(
            username='rec_p4_1',
            first_name='Meera',
            last_name='Kapoor',
            email='meera@one.com',
            password='StrongPass!123',
        )
        self.recruiter1.profile.role = Profile.ROLE_RECRUITER
        self.recruiter1.profile.company_name = 'OneTech'
        self.recruiter1.profile.save()

        self.recruiter2 = User.objects.create_user(
            username='rec_p4_2',
            email='other@two.com',
            password='StrongPass!123',
        )
        self.recruiter2.profile.role = Profile.ROLE_RECRUITER
        self.recruiter2.profile.company_name = 'TwoTech'
        self.recruiter2.profile.save()

        self.candidate = User.objects.create_user(
            username='cand_p4',
            first_name='Kabir',
            last_name='Verma',
            email='kabir@example.com',
            password='StrongPass!123',
        )
        self.candidate.profile.role = Profile.ROLE_CANDIDATE
        self.candidate.profile.skills = 'Python, Django'
        self.candidate.profile.location = 'Mumbai'
        self.candidate.profile.save()

        self.job = Job.objects.create(
            title='Full Stack Django Developer',
            company_name='OneTech',
            recruiter=self.recruiter1,
            location='Mumbai',
            category='Software Development',
            employment_type='Full-time',
            experience_level='Fresher / Entry Level',
            remote_type='On-site',
            description='Build Django apps.',
            responsibilities='Develop features.',
            requirements='Django and MySQL.',
            skills_required='Python, Django, MySQL',
            deadline=self.deadline,
            is_active=True,
        )

        self.application = Application.objects.create(
            candidate=self.candidate,
            job=self.job,
            cover_letter='Looking forward to joining OneTech.',
            status=Application.STATUS_APPLIED,
        )

    def test_recruiter_views_applicants_and_updates_status(self):
        self.client.login(username='rec_p4_1', password='StrongPass!123')

        dash_resp = self.client.get(reverse('recruiter_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context['total_applicants_count'], 1)

        list_resp = self.client.get(reverse('job_applicants', args=[self.job.pk]))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, 'Kabir Verma')

        update_resp = self.client.post(
            reverse('update_application_status', args=[self.application.pk]),
            {'status': Application.STATUS_SHORTLISTED},
        )
        self.assertRedirects(update_resp, reverse('applicant_detail', args=[self.application.pk]))
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.STATUS_SHORTLISTED)

        # Candidate immediately sees updated status in their application tracking view
        self.client.logout()
        self.client.login(username='cand_p4', password='StrongPass!123')
        cand_apps = self.client.get(reverse('candidate_applications'))
        self.assertContains(cand_apps, 'Shortlisted')

    def test_other_recruiter_and_candidate_cannot_manage_applicants(self):
        self.client.login(username='rec_p4_2', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('job_applicants', args=[self.job.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('applicant_detail', args=[self.application.pk])).status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse('update_application_status', args=[self.application.pk]),
                {'status': Application.STATUS_REJECTED},
            ).status_code,
            403,
        )
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.STATUS_APPLIED)
        self.client.logout()

        self.client.login(username='cand_p4', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('recruiter_applicants')).status_code, 403)

    def test_recruiter_company_profile_update(self):
        self.client.login(username='rec_p4_1', password='StrongPass!123')
        resp = self.client.post(
            reverse('recruiter_profile'),
            {
                'first_name': 'Meera',
                'last_name': 'Kapoor',
                'email': 'meera@one.com',
                'company_name': 'OneTech Solutions',
                'company_website': 'https://onetech.example.com',
                'company_description': 'Modern software engineering team.',
                'phone': '9876543210',
                'location': 'Pune',
            },
        )
        self.assertRedirects(resp, reverse('recruiter_profile'))
        self.recruiter1.profile.refresh_from_db()
        self.assertEqual(self.recruiter1.profile.company_name, 'OneTech Solutions')
        self.assertEqual(self.recruiter1.profile.location, 'Pune')


class Phase5InterviewTests(TestCase):
    """Verify scheduling, editing, cancelling, permissions, and candidate interview views."""

    def setUp(self):
        self.interview_date = timezone.localdate() + timedelta(days=5)
        self.job_deadline = timezone.localdate() + timedelta(days=20)

        self.recruiter1 = User.objects.create_user(
            username='rec_p5_1',
            email='rec5_1@company.com',
            password='StrongPass!123',
        )
        self.recruiter1.profile.role = Profile.ROLE_RECRUITER
        self.recruiter1.profile.company_name = 'SkyLabs'
        self.recruiter1.profile.save()

        self.recruiter2 = User.objects.create_user(
            username='rec_p5_2',
            email='rec5_2@company.com',
            password='StrongPass!123',
        )
        self.recruiter2.profile.role = Profile.ROLE_RECRUITER
        self.recruiter2.profile.company_name = 'OtherLabs'
        self.recruiter2.profile.save()

        self.candidate = User.objects.create_user(
            username='cand_p5',
            first_name='Neha',
            last_name='Joshi',
            email='neha@example.com',
            password='StrongPass!123',
        )
        self.candidate.profile.role = Profile.ROLE_CANDIDATE
        self.candidate.profile.save()

        self.job = Job.objects.create(
            title='QA Automation Engineer',
            company_name='SkyLabs',
            recruiter=self.recruiter1,
            location='Bengaluru',
            category='Testing / QA',
            employment_type='Full-time',
            experience_level='Fresher / Entry Level',
            remote_type='Hybrid',
            description='Automate web tests.',
            responsibilities='Write test suites.',
            requirements='Python and Selenium.',
            skills_required='Python, QA',
            deadline=self.job_deadline,
            is_active=True,
        )

        self.application = Application.objects.create(
            candidate=self.candidate,
            job=self.job,
            status=Application.STATUS_SHORTLISTED,
        )

    def test_recruiter_schedules_edits_cancels_and_candidate_views_interview(self):
        self.client.login(username='rec_p5_1', password='StrongPass!123')

        # Online interview without meeting_link should fail form validation
        bad_resp = self.client.post(
            reverse('schedule_interview', args=[self.application.pk]),
            {
                'scheduled_date': self.interview_date.isoformat(),
                'scheduled_time': '10:30',
                'interview_type': Interview.TYPE_ONLINE,
                'meeting_link': '',
                'notes': 'Technical round',
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertEqual(Interview.objects.count(), 0)

        # Valid online interview creation updates application status to Interview
        ok_resp = self.client.post(
            reverse('schedule_interview', args=[self.application.pk]),
            {
                'scheduled_date': self.interview_date.isoformat(),
                'scheduled_time': '10:30',
                'interview_type': Interview.TYPE_ONLINE,
                'meeting_link': 'https://meet.example.com/room-101',
                'notes': 'Technical interview round 1',
            },
        )
        self.assertRedirects(ok_resp, reverse('applicant_detail', args=[self.application.pk]))
        interview = Interview.objects.get(application=self.application)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.STATUS_INTERVIEW)

        # Candidate sees interview on dashboard and interviews page
        self.client.logout()
        self.client.login(username='cand_p5', password='StrongPass!123')
        cand_dash = self.client.get(reverse('candidate_dashboard'))
        self.assertEqual(cand_dash.context['interview_count'], 1)
        cand_interviews = self.client.get(reverse('candidate_interviews'))
        self.assertContains(cand_interviews, 'https://meet.example.com/room-101')
        self.assertContains(cand_interviews, 'QA Automation Engineer')
        self.client.logout()

        # Recruiter edits and cancels interview
        self.client.login(username='rec_p5_1', password='StrongPass!123')
        edit_resp = self.client.post(
            reverse('edit_interview', args=[interview.pk]),
            {
                'scheduled_date': self.interview_date.isoformat(),
                'scheduled_time': '14:00',
                'interview_type': Interview.TYPE_IN_PERSON,
                'location': 'SkyLabs HQ, Floor 3',
                'notes': 'Switched to office round',
                'status': Interview.STATUS_SCHEDULED,
            },
        )
        self.assertRedirects(edit_resp, reverse('recruiter_interviews'))
        interview.refresh_from_db()
        self.assertEqual(interview.interview_type, Interview.TYPE_IN_PERSON)
        self.assertEqual(interview.location, 'SkyLabs HQ, Floor 3')

        cancel_resp = self.client.post(reverse('cancel_interview', args=[interview.pk]))
        self.assertRedirects(cancel_resp, reverse('recruiter_interviews'))
        interview.refresh_from_db()
        self.assertEqual(interview.status, Interview.STATUS_CANCELLED)

    def test_interview_ownership_and_role_restrictions(self):
        interview = Interview.objects.create(
            application=self.application,
            scheduled_date=self.interview_date,
            scheduled_time='11:00:00',
            interview_type=Interview.TYPE_ONLINE,
            meeting_link='https://meet.example.com/abc',
        )

        # Another recruiter cannot schedule, edit, or cancel
        self.client.login(username='rec_p5_2', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('schedule_interview', args=[self.application.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('edit_interview', args=[interview.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('cancel_interview', args=[interview.pk])).status_code, 403)
        self.client.logout()

        # Candidate cannot access recruiter interview list or edit/cancel
        self.client.login(username='cand_p5', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('recruiter_interviews')).status_code, 403)
        self.assertEqual(self.client.post(reverse('cancel_interview', args=[interview.pk])).status_code, 403)


@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class Phase6QualityAndSecurityTests(TestCase):
    """Verify spoofed PDF rejection, open-redirect protection, and POST-only guards."""

    def setUp(self):
        self.candidate = User.objects.create_user(
            username='sec_cand',
            email='seccand@example.com',
            password='StrongPass!123',
        )
        self.candidate.profile.role = Profile.ROLE_CANDIDATE
        self.candidate.profile.save()

        self.recruiter = User.objects.create_user(
            username='sec_rec',
            email='secrec@company.com',
            password='StrongPass!123',
        )
        self.recruiter.profile.role = Profile.ROLE_RECRUITER
        self.recruiter.profile.company_name = 'SecureCo'
        self.recruiter.profile.save()

        self.job = Job.objects.create(
            title='Security Analyst',
            company_name='SecureCo',
            recruiter=self.recruiter,
            location='Remote',
            category='Software Development',
            employment_type='Full-time',
            experience_level='Fresher / Entry Level',
            remote_type='Remote',
            description='Protect systems.',
            responsibilities='Audit code.',
            requirements='Security basics.',
            skills_required='Security, Python',
            deadline=timezone.localdate() + timedelta(days=10),
            is_active=True,
        )

    def test_spoofed_pdf_signature_is_rejected(self):
        self.client.login(username='sec_cand', password='StrongPass!123')
        fake_pdf = SimpleUploadedFile('fake.pdf', b'Not really a PDF', content_type='application/pdf')
        resp = self.client.post(
            reverse('candidate_profile'),
            {
                'first_name': 'Sec',
                'last_name': 'Cand',
                'email': 'seccand@example.com',
                'resume': fake_pdf,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Invalid PDF content')

    def test_open_redirect_on_login_is_blocked(self):
        resp = self.client.post(
            reverse('login'),
            {
                'username': 'sec_cand',
                'password': 'StrongPass!123',
                'next': 'https://evil.example.com/phish',
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse('candidate_dashboard'))

    def test_post_only_endpoints_reject_get_requests(self):
        self.client.login(username='sec_rec', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertEqual(self.client.get(reverse('job_delete', args=[self.job.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse('job_toggle_active', args=[self.job.pk])).status_code, 405)
        self.client.logout()

        self.client.login(username='sec_cand', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('toggle_save_job', args=[self.job.pk])).status_code, 405)

    def test_company_search_pagination_and_404_job(self):
        # Create extra jobs to verify pagination (6 per page) and company search
        for idx in range(7):
            Job.objects.create(
                title=f'Support Engineer {idx}',
                company_name='SecureCo',
                recruiter=self.recruiter,
                location='Pune',
                category='Software Development',
                employment_type='Full-time',
                experience_level='Fresher / Entry Level',
                remote_type='Hybrid',
                description='Help customers.',
                responsibilities='Troubleshoot.',
                requirements='Communication.',
                skills_required='SQL, Linux',
                deadline=timezone.localdate() + timedelta(days=15),
                is_active=True,
            )

        page1 = self.client.get(reverse('job_list'), {'q': 'SecureCo'})
        self.assertEqual(page1.status_code, 200)
        self.assertEqual(len(page1.context['jobs']), 6)

        page2 = self.client.get(reverse('job_list'), {'q': 'SecureCo', 'page': 2})
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(len(page2.context['jobs']), 2)

        missing = self.client.get(reverse('job_detail', args=[999999]))
        self.assertEqual(missing.status_code, 404)


class LiveJobsAndJsonLdTests(TestCase):
    """Verify Remotive live job sync, external job behavior, and Google Jobs JSON-LD."""

    def setUp(self):
        self.candidate = User.objects.create_user(
            username='live_cand',
            email='livecand@example.com',
            password='StrongPass!123',
        )
        self.candidate.profile.role = Profile.ROLE_CANDIDATE
        self.candidate.profile.save()

        self.recruiter = User.objects.create_user(
            username='live_rec',
            email='liverec@company.com',
            password='StrongPass!123',
        )
        self.recruiter.profile.role = Profile.ROLE_RECRUITER
        self.recruiter.profile.company_name = 'LiveTech'
        self.recruiter.profile.save()

    @patch('core.live_jobs.urllib.request.urlopen')
    def test_sync_remotive_jobs_creates_and_updates_without_duplicates(self, mock_urlopen):
        sample_payload = {
            'jobs': [
                {
                    'id': 9001,
                    'title': 'Python Django Engineer',
                    'company_name': 'CloudScale',
                    'category': 'Software Development',
                    'job_type': 'full_time',
                    'candidate_required_location': 'Worldwide',
                    'salary': '$70,000 - $95,000',
                    'url': 'https://remotive.com/remote-jobs/software-dev/python-9001',
                    'tags': ['Python', 'Django', 'MySQL'],
                    'description': '<p>Build scalable <strong>Django</strong> apps.</p>',
                }
            ]
        }

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(sample_payload).encode('utf-8')
        mock_resp.__enter__.return_value = mock_resp
        mock_urlopen.return_value = mock_resp

        created, updated = sync_remotive_jobs(limit=10)
        self.assertEqual((created, updated), (1, 0))

        job = Job.objects.get(source_name='Remotive', external_id='9001')
        self.assertTrue(job.is_external)
        self.assertEqual(job.category, 'Software Development')
        self.assertEqual(job.get_salary_display(), '$70,000 - $95,000')
        self.assertIn('Build scalable Django apps.', job.description)

        # Re-syncing updates existing row rather than creating a duplicate
        created2, updated2 = sync_remotive_jobs(limit=10)
        self.assertEqual((created2, updated2), (0, 1))
        self.assertEqual(Job.objects.filter(source_name='Remotive', external_id='9001').count(), 1)

        # Detail page renders Google Jobs JSON-LD and external apply button
        detail_resp = self.client.get(reverse('job_detail', args=[job.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, 'application/ld+json')
        self.assertContains(detail_resp, '"@type": "JobPosting"')
        self.assertContains(detail_resp, 'Apply on Remotive')

        # Candidates cannot submit internal ATS forms for external jobs
        self.client.login(username='live_cand', password='StrongPass!123')
        apply_resp = self.client.get(reverse('apply_for_job', args=[job.pk]))
        self.assertRedirects(apply_resp, reverse('job_detail', args=[job.pk]))

    def test_refresh_live_jobs_requires_recruiter_and_post(self):
        self.client.login(username='live_cand', password='StrongPass!123')
        self.assertEqual(self.client.post(reverse('refresh_live_jobs')).status_code, 403)
        self.client.logout()

        self.client.login(username='live_rec', password='StrongPass!123')
        self.assertEqual(self.client.get(reverse('refresh_live_jobs')).status_code, 405)
