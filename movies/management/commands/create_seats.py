from django.core.management.base import BaseCommand

from movies.models import Screen, Seat


class Command(BaseCommand):
    help = "Create seats for all screens"

    def handle(self, *args, **kwargs):

        rows = ["A", "B", "C", "D", "E", "F", "G", "H"]

        created = 0

        for screen in Screen.objects.all():

            for row in rows:

                for number in range(1, 9):

                    seat, is_created = Seat.objects.get_or_create(
                        screen=screen,
                        row=row,
                        number=number
                    )

                    if is_created:
                        created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{created} seats created successfully."
            )
        )