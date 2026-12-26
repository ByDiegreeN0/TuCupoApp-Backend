"""For the forms of Django Admin that have an image."""

from django import forms

from apps.common.errors import ApiError
from apps.images.services import store_image


class ImageUploadForm(forms.ModelForm):
    """The uploaded file replaces the value of `image_field`."""

    image_field = "image"

    upload = forms.FileField(
        label="Subir imagen", required=False, help_text="JPEG, PNG o WebP. Reemplaza la actual."
    )

    def clean(self):
        data = super().clean()
        file = data.get("upload")
        if file and not self.errors:
            try:
                data[self.image_field] = store_image(file, size=file.size)
            except ApiError as error:
                self.add_error("upload", error.message)
        return data
