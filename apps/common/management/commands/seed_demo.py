import unicodedata
from datetime import date, timedelta
from pathlib import Path
from random import Random
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.files.storage import default_storage
from django.core.management import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import ADMIN, CLIENT, Role, User
from apps.appointments.models import Appointment, AppointmentChange, Status
from apps.appointments.selectors import get_business_hours
from apps.common.demo import data
from apps.common.demo.agenda import Agenda
from apps.faq.models import FaqItem
from apps.images.references import FOLDER
from apps.images.services import store_image
from apps.services.models import Service

IMAGES = Path(data.__file__).parent / "images"


class Command(BaseCommand):
    help = "Carga datos de ejemplo. Se puede repetir sin duplicar. No funciona en producción."

    @transaction.atomic
    def handle(self, *args, **options):
        if settings.IS_PRODUCTION:
            raise CommandError("Los datos de ejemplo no se cargan en producción.")
        self.now = timezone.now()
        self.random = Random(11)  # noqa: S311 - Sample data, not secrets.

        admin = self.account(data.ADMIN, ADMIN, is_staff=True, is_superuser=True)
        demo, *others = self.clients()
        services = self.services()
        self.faq()
        created = self.appointments(admin, demo, others, services)

        if options["verbosity"] > 0:
            self.stdout.write(self.style.SUCCESS("Datos de ejemplo listos."))
            self.stdout.write(
                f"Clientes: {len(others) + 1}. Servicios: {len(services)}. Citas nuevas: {created}."
            )
            for account in (data.ADMIN, data.DEMO_CLIENT):
                self.stdout.write(f"  {account['email']} / {account['password']}")

    def account(self, person: dict, role: str, **extra) -> User:
        """An account that already exists is left as it is."""
        fields = {key: value for key, value in person.items() if key != "email"}
        fields["password"] = make_password(fields["password"])
        user, created = User.objects.get_or_create(
            email=person["email"], defaults={**fields, **extra}
        )
        if created:
            user.roles.add(Role.objects.get(code=role))
        return user

    def clients(self) -> list[User]:
        demo = self.account(data.DEMO_CLIENT, CLIENT, **self.client_details())
        role = Role.objects.get(code=CLIENT)
        # Calculated once: it is slow on purpose.
        password = make_password(data.DEMO_CLIENT["password"])
        clients = [demo]
        for name in data.OTHER_CLIENTS:
            plain = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode()
            user, created = User.objects.get_or_create(
                email=f"{plain.lower().replace(' ', '.')}@correo.co",
                defaults={
                    "name": name,
                    "password": password,
                    "phone": f"30{self.random.randint(10**7, 10**8 - 1)}",
                    **self.client_details(),
                },
            )
            if created:
                user.roles.add(role)
            clients.append(user)
        return clients

    def client_details(self) -> dict:
        return {
            "birth_date": date(
                self.random.randint(1968, 2006),
                self.random.randint(1, 12),
                self.random.randint(1, 28),
            ),
            "notes": self.random.choice(data.NOTES),
            "registered_at": self.now - timedelta(days=self.random.randint(370, 700)),
        }

    def services(self) -> list[Service]:
        services = []
        for position, item in enumerate(data.SERVICES):
            image = self.image(item["image"])
            # The list shows the newest first: the first one here is the newest.
            created_at = self.now - timedelta(minutes=position)
            service, _ = Service.objects.get_or_create(
                name=item["name"], defaults={**item, "image": image, "created_at": created_at}
            )
            services.append(service)
        return services

    def image(self, file_name: str) -> str:
        """Always under the same name, so repeating the command does not add files."""
        name = uuid5(NAMESPACE_URL, f"mobileia-demo/{file_name}").hex
        reference = f"{FOLDER}/{name}.png"
        if not default_storage.exists(reference):
            path = IMAGES / file_name
            with path.open("rb") as file:
                store_image(file, size=path.stat().st_size, name=name)
        return reference

    def faq(self) -> None:
        for position, (question, answer) in enumerate(data.FAQ, start=1):
            FaqItem.objects.get_or_create(
                question=question, defaults={"answer": answer, "position": position}
            )

    def appointments(
        self, admin: User, demo: User, others: list[User], services: list[Service]
    ) -> int:
        if Appointment.objects.filter(client__in=[demo, *others]).exists():
            return 0
        booked = Appointment.objects.exclude(status=Status.CANCELED)
        agenda = Agenda(
            now=self.now,
            hours=get_business_hours(),
            services=services,
            admin=admin,
            demo=demo,
            others=others,
            taken=list(booked.values_list("start", "end")),
        )
        appointments = agenda.build()
        changes = [change for item in appointments for change in agenda.close(item)]
        Appointment.objects.bulk_create(appointments, batch_size=500)
        AppointmentChange.objects.bulk_create(changes, batch_size=500)
        return len(appointments)
