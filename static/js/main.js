/* =========================================================
   HireFlow — Vanilla JavaScript Enhancements
   ========================================================= */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Toggle password visibility on login and registration forms
    const toggleButtons = document.querySelectorAll('[data-toggle-password]');
    toggleButtons.forEach(function (button) {
        button.addEventListener('click', function () {
            const inputGroup = button.closest('.input-group');
            if (!inputGroup) return;
            const input = inputGroup.querySelector('input');
            const icon = button.querySelector('i');
            if (!input) return;

            if (input.type === 'password') {
                input.type = 'text';
                if (icon) {
                    icon.classList.remove('bi-eye');
                    icon.classList.add('bi-eye-slash');
                }
            } else {
                input.type = 'password';
                if (icon) {
                    icon.classList.remove('bi-eye-slash');
                    icon.classList.add('bi-eye');
                }
            }
        });
    });

    // 2. Auto-dismiss flash alert messages after 5 seconds
    const alerts = document.querySelectorAll('.hf-auto-dismiss');
    alerts.forEach(function (alertEl) {
        setTimeout(function () {
            if (typeof bootstrap !== 'undefined' && bootstrap.Alert) {
                const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
                bsAlert.close();
            }
        }, 5000);
    });

    // 3. Simple confirmation prompt for destructive actions
    const confirmForms = document.querySelectorAll('form[data-confirm]');
    confirmForms.forEach(function (form) {
        form.addEventListener('submit', function (event) {
            const message = form.getAttribute('data-confirm') || 'Are you sure?';
            if (!window.confirm(message)) {
                event.preventDefault();
            }
        });
    });

    // 4. Highlight Meeting Link vs Venue Location on the Interview form
    const interviewTypeSelect = document.getElementById('id_interview_type');
    const meetingLinkInput = document.getElementById('id_meeting_link');
    const locationInput = document.getElementById('id_location');

    if (interviewTypeSelect && meetingLinkInput && locationInput) {
        const meetingGroup = meetingLinkInput.closest('.col-12');
        const locationGroup = locationInput.closest('.col-12');

        function updateInterviewModeFields() {
            const mode = interviewTypeSelect.value;
            if (meetingGroup && locationGroup) {
                if (mode === 'Online') {
                    meetingGroup.style.display = 'block';
                    locationGroup.style.display = 'none';
                } else {
                    meetingGroup.style.display = 'none';
                    locationGroup.style.display = 'block';
                }
            }
        }

        updateInterviewModeFields();
        interviewTypeSelect.addEventListener('change', updateInterviewModeFields);
    }
});
