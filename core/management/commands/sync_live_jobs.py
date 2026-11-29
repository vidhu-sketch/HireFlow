"""
Management command to import live remote job openings into HireFlow's MySQL database.
Usage: python manage.py sync_live_jobs --limit 20
"""

from django.core.management.base import BaseCommand, CommandError

from core.live_jobs import sync_remotive_jobs


class Command(BaseCommand):
    help = 'Fetch live remote jobs from Remotive and store/update them in MySQL.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit',
            type=int,
            default=20,
            help='Maximum number of live jobs to fetch (default: 20).',
        )

    def handle(self, *args, **options):
        limit = options['limit']
        try:
            created, updated = sync_remotive_jobs(limit=limit)
        except Exception as exc:
            raise CommandError(f'Failed to sync live jobs: {exc}') from exc

        self.stdout.write(
            self.style.SUCCESS(
                f'Live jobs synced successfully: {created} created, {updated} updated.'
            )
        )
