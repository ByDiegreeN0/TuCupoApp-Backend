"""Pages of the contract: 20 per page, and a page out of range is empty."""

from collections.abc import Callable

from django.db.models import QuerySet
from drf_spectacular.utils import inline_serializer
from rest_framework import serializers

PAGE_SIZE = 20


class PageQuery(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, default=1)


def paginate(queryset: QuerySet, page: int, serialize: Callable) -> dict:
    total = queryset.count()
    start = (page - 1) * PAGE_SIZE
    # Without asking the database for an offset that could be too big for it.
    items = serialize(queryset[start : start + PAGE_SIZE]) if start < total else []
    return {"items": items, "page": page, "pageSize": PAGE_SIZE, "total": total}


def page_schema(item: type[serializers.Serializer]) -> serializers.Serializer:
    """Describes a page in the OpenAPI documentation."""
    return inline_serializer(
        name=f"{item.__name__.removesuffix('Serializer')}Page",
        fields={
            "items": item(many=True),
            "page": serializers.IntegerField(),
            "pageSize": serializers.IntegerField(),
            "total": serializers.IntegerField(),
        },
    )
