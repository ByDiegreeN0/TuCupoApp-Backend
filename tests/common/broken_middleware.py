"""Middleware that always fails, for the error tests."""


def broken(get_response):
    def middleware(request):
        raise RuntimeError("broken")

    return middleware
