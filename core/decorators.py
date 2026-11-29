"""
Role-based access control decorators for HireFlow views.
Always check permissions in the backend, not only in HTML templates.
"""

from functools import wraps
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from core.models import Profile


def _role_required(required_role, denied_message):
    """
    Factory that builds a view decorator checking both login status
    and the user's Profile role.
    """
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            profile, _ = Profile.objects.get_or_create(user=request.user)
            if profile.role != required_role:
                return render(
                    request,
                    'core/403.html',
                    {'denied_message': denied_message},
                    status=403,
                )
            return view_func(request, *args, **kwargs)

        return wrapped_view

    return decorator


candidate_required = _role_required(
    Profile.ROLE_CANDIDATE,
    'This page is available only to Candidate accounts.',
)

recruiter_required = _role_required(
    Profile.ROLE_RECRUITER,
    'This page is available only to Recruiter accounts.',
)
