from rest_framework import parsers
from rest_framework.exceptions import ParseError


class JSONParser(parsers.JSONParser):
    def parse(self, *args, **kwargs):
        try:
            return super().parse(*args, **kwargs)
        except RecursionError as error:
            # Only here: anywhere else it would be a failure of ours.
            raise ParseError("El JSON tiene demasiados niveles.") from error
