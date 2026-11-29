/* =========================================================
   HireFlow — Interactive Vanilla JavaScript Behaviors
   ========================================================= */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Toggle password visibility on login and registration forms
    document.querySelectorAll('[data-toggle-password]').forEach(function (button) {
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

    // 2. Auto-dismiss flash alerts after 5 seconds
    document.querySelectorAll('.hf-auto-dismiss').forEach(function (alertEl) {
        setTimeout(function () {
            if (typeof bootstrap !== 'undefined' && bootstrap.Alert) {
                bootstrap.Alert.getOrCreateInstance(alertEl).close();
            }
        }, 5000);
    });

    // 3. Sleek Bootstrap confirmation modal for destructive actions
    const confirmModalEl = document.getElementById('hfConfirmModal');
    const confirmMessageEl = document.getElementById('hfConfirmModalMessage');
    const confirmSubmitBtn = document.getElementById('hfConfirmModalSubmit');
    let pendingConfirmForm = null;

    document.querySelectorAll('form[data-confirm]').forEach(function (form) {
        form.addEventListener('submit', function (event) {
            if (form.dataset.confirmed === 'true') return;
            const message = form.getAttribute('data-confirm') || 'Are you sure you want to proceed?';

            if (confirmModalEl && typeof bootstrap !== 'undefined' && bootstrap.Modal) {
                event.preventDefault();
                pendingConfirmForm = form;
                if (confirmMessageEl) confirmMessageEl.textContent = message;
                bootstrap.Modal.getOrCreateInstance(confirmModalEl).show();
            } else if (!window.confirm(message)) {
                event.preventDefault();
            }
        });
    });

    if (confirmSubmitBtn) {
        confirmSubmitBtn.addEventListener('click', function () {
            if (pendingConfirmForm) {
                pendingConfirmForm.dataset.confirmed = 'true';
                pendingConfirmForm.submit();
            }
        });
    }

    // 4. Toggle Meeting Link vs Office Location on the Interview form
    const interviewTypeSelect = document.getElementById('id_interview_type');
    const meetingLinkInput = document.getElementById('id_meeting_link');
    const locationInput = document.getElementById('id_location');

    if (interviewTypeSelect && meetingLinkInput && locationInput) {
        const meetingGroup = meetingLinkInput.closest('.col-12');
        const locationGroup = locationInput.closest('.col-12');

        function updateInterviewModeFields() {
            if (!meetingGroup || !locationGroup) return;
            if (interviewTypeSelect.value === 'Online') {
                meetingGroup.style.display = 'block';
                locationGroup.style.display = 'none';
            } else {
                meetingGroup.style.display = 'none';
                locationGroup.style.display = 'block';
            }
        }

        updateInterviewModeFields();
        interviewTypeSelect.addEventListener('change', updateInterviewModeFields);
    }

    // 5. Submit loading feedback to avoid duplicate form posts
    document.querySelectorAll('form[data-loading-text]').forEach(function (form) {
        form.addEventListener('submit', function () {
            const submitBtn = form.querySelector('button[type="submit"]');
            const loadingText = form.getAttribute('data-loading-text');
            if (submitBtn && loadingText) {
                submitBtn.disabled = true;
                submitBtn.textContent = loadingText;
            }
        });
    });

    // 6. Interactive Homepage Role Switcher (Candidate vs Recruiter)
    const modeButtons = document.querySelectorAll('[data-role-mode]');
    const modePanels = document.querySelectorAll('[data-role-panel]');
    if (modeButtons.length && modePanels.length) {
        modeButtons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                const target = btn.getAttribute('data-role-mode');
                modeButtons.forEach(function (b) { b.classList.remove('active'); });
                btn.classList.add('active');
                modePanels.forEach(function (panel) {
                    panel.classList.toggle('d-none', panel.getAttribute('data-role-panel') !== target);
                });
            });
        });
    }

    // 7. Interactive Homepage Category Pills & Search Chips
    const homeCategoryButtons = document.querySelectorAll('[data-home-category]');
    const homeJobItems = document.querySelectorAll('[data-job-category]');
    const homeEmptyFilterMsg = document.getElementById('homeCategoryEmpty');
    if (homeCategoryButtons.length && homeJobItems.length) {
        homeCategoryButtons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                const chosen = btn.getAttribute('data-home-category');
                homeCategoryButtons.forEach(function (b) { b.classList.remove('active'); });
                btn.classList.add('active');

                let visibleCount = 0;
                homeJobItems.forEach(function (item) {
                    const matches = chosen === 'all' || item.getAttribute('data-job-category') === chosen;
                    item.classList.toggle('d-none', !matches);
                    if (matches) visibleCount += 1;
                });

                if (homeEmptyFilterMsg) {
                    homeEmptyFilterMsg.classList.toggle('d-none', visibleCount > 0);
                }
            });
        });
    }

    document.querySelectorAll('[data-quick-query]').forEach(function (chip) {
        chip.addEventListener('click', function () {
            const input = document.getElementById('homeSearchQuery');
            const form = document.getElementById('homeSearchForm');
            if (input && form) {
                input.value = chip.getAttribute('data-quick-query') || '';
                form.submit();
            }
        });
    });

    // 8. Interactive Job Quick-Preview Offcanvas Drawer
    const quickViewTitle = document.getElementById('qvJobTitle');
    const quickViewMeta = document.getElementById('qvJobMeta');
    const quickViewTags = document.getElementById('qvJobTags');
    const quickViewDesc = document.getElementById('qvJobDescription');
    const quickViewLink = document.getElementById('qvJobDetailLink');

    document.querySelectorAll('[data-quick-view]').forEach(function (btn) {
        btn.addEventListener('click', function () {
            if (quickViewTitle) quickViewTitle.textContent = btn.dataset.title || '';
            if (quickViewMeta) quickViewMeta.textContent = (btn.dataset.company || '') + ' · ' + (btn.dataset.location || '');
            if (quickViewDesc) quickViewDesc.textContent = btn.dataset.description || '';
            if (quickViewLink) quickViewLink.href = btn.dataset.url || '#';
            if (quickViewTags) {
                quickViewTags.innerHTML = '';
                [btn.dataset.type, btn.dataset.remote, btn.dataset.salary, btn.dataset.deadline]
                    .filter(Boolean)
                    .forEach(function (label) {
                        const span = document.createElement('span');
                        span.className = 'hf-tag';
                        span.textContent = label;
                        quickViewTags.appendChild(span);
                    });
            }
        });
    });

    // 9. Interactive Job Board Client-Side Sort
    const sortSelect = document.getElementById('jobSortSelect');
    const jobListContainer = document.getElementById('jobListContainer');
    if (sortSelect && jobListContainer) {
        sortSelect.addEventListener('change', function () {
            const items = Array.from(jobListContainer.children);
            const mode = sortSelect.value;
            items.sort(function (a, b) {
                if (mode === 'title') {
                    return (a.dataset.sortTitle || '').localeCompare(b.dataset.sortTitle || '');
                }
                if (mode === 'company') {
                    return (a.dataset.sortCompany || '').localeCompare(b.dataset.sortCompany || '');
                }
                return Number(a.dataset.sortOrder || 0) - Number(b.dataset.sortOrder || 0);
            });
            items.forEach(function (item) { jobListContainer.appendChild(item); });
        });
    }

    // 10. Interactive Status Filter Tabs (Applications & Dashboards)
    document.querySelectorAll('[data-filter-group]').forEach(function (tabBar) {
        const targetSelector = tabBar.getAttribute('data-filter-group');
        const buttons = tabBar.querySelectorAll('[data-status-filter]');
        const rows = document.querySelectorAll(targetSelector);

        buttons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                const chosen = btn.getAttribute('data-status-filter');
                buttons.forEach(function (b) { b.classList.remove('active'); });
                btn.classList.add('active');

                rows.forEach(function (row) {
                    const rowStatus = row.getAttribute('data-row-status') || '';
                    const show = chosen === 'all' || rowStatus === chosen;
                    row.classList.toggle('d-none', !show);
                });
            });
        });
    });

    // 11. Live Skill Chips Preview (Candidate Profile & Job Form)
    const skillInput = document.getElementById('id_skills') || document.getElementById('id_skills_required');
    const skillPreview = document.getElementById('liveSkillsPreview');
    if (skillInput && skillPreview) {
        function renderSkillChips() {
            const parts = skillInput.value.split(',').map(function (s) { return s.trim(); }).filter(Boolean);
            skillPreview.innerHTML = '';
            parts.slice(0, 12).forEach(function (skill) {
                const span = document.createElement('span');
                span.className = 'hf-tag hf-tag-accent';
                span.textContent = skill;
                skillPreview.appendChild(span);
            });
        }
        renderSkillChips();
        skillInput.addEventListener('input', renderSkillChips);
    }

    // 12. Live File Selection Feedback & Cover Letter Character Counter
    document.querySelectorAll('input[type="file"]').forEach(function (fileInput) {
        fileInput.addEventListener('change', function () {
            let note = fileInput.parentElement.querySelector('.hf-file-feedback');
            if (!note) {
                note = document.createElement('div');
                note.className = 'hf-file-feedback small text-success mt-1 fw-medium';
                fileInput.parentElement.appendChild(note);
            }
            if (fileInput.files && fileInput.files[0]) {
                const file = fileInput.files[0];
                const sizeKB = Math.max(1, Math.round(file.size / 1024));
                note.textContent = 'Selected: ' + file.name + ' (' + sizeKB + ' KB)';
            } else {
                note.textContent = '';
            }
        });
    });

    const coverLetterInput = document.getElementById('id_cover_letter');
    const coverLetterCount = document.getElementById('coverLetterCounter');
    if (coverLetterInput && coverLetterCount) {
        function updateCounter() {
            coverLetterCount.textContent = coverLetterInput.value.length + ' characters';
        }
        updateCounter();
        coverLetterInput.addEventListener('input', updateCounter);
    }
});
