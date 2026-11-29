"""
Helper to fetch live job openings from Remotive's public JSON API
and save or update them inside HireFlow's MySQL database.
"""

import html
import json
import re
import urllib.request
from datetime import timedelta

from django.utils import timezone
from django.utils.html import strip_tags

from core.models import Job


REMOTIVE_API_URL = 'https://remotive.com/api/remote-jobs?limit={limit}'

CATEGORY_MAP = {
    'software development': 'Software Development',
    'data analysis': 'Data Science',
    'data': 'Data Science',
    'ai / ml': 'AI / Machine Learning',
    'devops / sysadmin': 'DevOps',
    'design': 'UI / UX',
    'qa': 'Testing / QA',
    'business': 'Business',
    'sales / business': 'Business',
    'marketing': 'Business',
    'finance / legal': 'Business',
    'product': 'Business',
    'project management': 'Business',
}

EMPLOYMENT_TYPE_MAP = {
    'full_time': 'Full-time',
    'part_time': 'Part-time',
    'contract': 'Contract',
    'freelance': 'Contract',
    'internship': 'Internship',
}


def _clean_html_text(raw_html):
    """Convert raw HTML job description into clean readable plain text."""
    if not raw_html:
        return ''
    # Insert newlines before common block/list tags so paragraphs stay readable.
    spaced = re.sub(r'</?(p|div|li|br|h[1-6]|ul|ol)[^>]*>', '\n', raw_html, flags=re.IGNORECASE)
    plain = html.unescape(strip_tags(spaced))
    lines = [line.strip() for line in plain.splitlines()]
    cleaned = '\n'.join(line for line in lines if line)
    return cleaned[:4000]


def _map_category(raw_category):
    """Map Remotive category names to HireFlow's category choices."""
    key = (raw_category or '').strip().lower()
    return CATEGORY_MAP.get(key, 'Other')


def _map_employment_type(raw_type):
    """Map Remotive job_type strings to HireFlow's employment type choices."""
    key = (raw_type or '').strip().lower()
    return EMPLOYMENT_TYPE_MAP.get(key, 'Full-time')


def sync_remotive_jobs(limit=20):
    """
    Fetch live jobs from Remotive's public API and store them in MySQL.
    Returns a tuple: (created_count, updated_count).
    """
    url = REMOTIVE_API_URL.format(limit=int(limit))
    request = urllib.request.Request(
        url,
        headers={'User-Agent': 'HireFlow/1.0 (Portfolio Recruitment Platform)'},
    )

    with urllib.request.urlopen(request, timeout=15) as response:
        payload = json.loads(response.read().decode('utf-8'))

    jobs_data = payload.get('jobs', [])
    created_count = 0
    updated_count = 0
    default_deadline = timezone.localdate() + timedelta(days=30)

    for item in jobs_data:
        external_id = str(item.get('id', '')).strip()
        title = (item.get('title') or '').strip()[:255]
        company_name = (item.get('company_name') or 'Unknown Company').strip()[:200]
        external_url = (item.get('url') or '').strip()[:500]

        if not external_id or not title or not external_url:
            continue

        location = (item.get('candidate_required_location') or 'Remote').strip()[:255]
        tags = item.get('tags') or []
        skills_text = ', '.join(str(tag).strip() for tag in tags[:10] if str(tag).strip())
        if not skills_text:
            skills_text = _map_category(item.get('category'))

        clean_description = _clean_html_text(item.get('description', ''))
        if not clean_description:
            clean_description = f'Live remote job opening for {title} at {company_name}.'

        _, created = Job.objects.update_or_create(
            source_name='Remotive',
            external_id=external_id,
            defaults={
                'title': title,
                'company_name': company_name,
                'recruiter': None,
                'location': location,
                'category': _map_category(item.get('category')),
                'employment_type': _map_employment_type(item.get('job_type')),
                'experience_level': 'Mid Level (2-4 years)',
                'remote_type': 'Remote',
                'salary_text': (item.get('salary') or '').strip()[:120],
                'description': clean_description,
                'responsibilities': 'See full role responsibilities on the official job listing.',
                'requirements': f'Required skills: {skills_text}. Visit the external listing for complete qualifications.',
                'skills_required': skills_text[:500],
                'deadline': default_deadline,
                'is_active': True,
                'is_external': True,
                'external_url': external_url,
            },
        )

        if created:
            created_count += 1
        else:
            updated_count += 1

    return created_count, updated_count
