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
from apps.businesses.models import Business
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

        for sample in data.SAMPLES:
            self.business = self.find_or_create_business(sample)
            # Only the first one manages the platform too, in Django Admin.
            manages = sample is data.BARBERSHOP
            admin = self.account(sample.admin, ADMIN, is_staff=manages, is_superuser=manages)
            demo, *others = self.clients(sample)
            services = self.services(sample)
            self.faq(sample)
            created = self.appointments(admin, demo, others, services)

            if options["verbosity"] > 0:
                self.stdout.write(self.style.SUCCESS(f"{self.business} ({self.business.code})"))
                self.stdout.write(
                    f"  Clientes: {len(others) + 1}. Servicios: {len(services)}. "
                    f"Citas nuevas: {created}."
                )
                for account in (sample.admin, sample.client):
                    self.stdout.write(f"  {account['email']} / {account['password']}")

    def find_or_create_business(self, sample: data.Sample) -> Business:
        """The one of its administrator, even if the code was changed while trying the app."""
        admin = User.objects.filter(email=sample.admin["email"]).select_related("business").first()
        if admin and admin.business:
            return admin.business
        business, _ = Business.objects.get_or_create(
            code=sample.business["code"], defaults=sample.business
        )
        return business

    def account(self, person: dict, role: str, **extra) -> User:
        """An account that already exists is left as it is."""
        fields = {key: value for key, value in person.items() if key != "email"}
        fields["password"] = make_password(fields["password"])
        user, created = User.objects.get_or_create(
            email=person["email"], defaults={**fields, "business": self.business, **extra}
        )
        if created:
            user.roles.add(Role.objects.get(code=role))
        return user

    def clients(self, sample: data.Sample) -> list[User]:
        demo = self.account(sample.client, CLIENT, **self.client_details())
        role = Role.objects.get(code=CLIENT)
        # Calculated once: it is slow on purpose.
        password = make_password(sample.client["password"])
        clients = [demo]
        for name in sample.others:
            plain = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode()
            user, created = User.objects.get_or_create(
                email=f"{plain.lower().replace(' ', '.')}@correo.co",
                defaults={
                    "business": self.business,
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

    def services(self, sample: data.Sample) -> list[Service]:
        services = []
        for position, item in enumerate(sample.services):
            image = self.image(item["image"]) if "image" in item else ""
            # The list shows the newest first: the first one here is the newest.
            created_at = self.now - timedelta(minutes=position)
            service, _ = Service.objects.get_or_create(
                business=self.business,
                name=item["name"],
                defaults={**item, "image": image, "created_at": created_at},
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

    def faq(self, sample: data.Sample) -> None:
        for position, (question, answer) in enumerate(sample.faq, start=1):
            FaqItem.objects.get_or_create(
                business=self.business,
                question=question,
                defaults={"answer": answer, "position": position},
            )

    def appointments(
        self, admin: User, demo: User, others: list[User], services: list[Service]
    ) -> int:
        if Appointment.objects.filter(client__in=[demo, *others]).exists():
            return 0
        booked = Appointment.objects.filter(business=self.business).exclude(status=Status.CANCELED)
        agenda = Agenda(
            now=self.now,
            business=self.business,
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
