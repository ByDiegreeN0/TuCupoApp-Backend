from drf_spectacular.openapi import AutoSchema


class Schema(AutoSchema):
    """Tells in the OpenAPI documentation what each operation requires."""

    def get_description(self):
        required = self.view.access.get(self.method)
        if required is None:
            return "Público."
        if not required:
            return "Requiere una sesión."
        return "Permiso: " + " o ".join(f"`{code}`" for code in required) + "."
