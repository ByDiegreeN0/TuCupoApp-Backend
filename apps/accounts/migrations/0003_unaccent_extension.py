"""Lets PostgreSQL search ignoring accents."""

from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_roles_and_permissions")]
    operations = [UnaccentExtension()]
