"""
photos.py  -  PROFILE PHOTO UPLOAD

Rules:
  * Only JPG, PNG or WEBP images, max 2 MB.
  * The file is opened with Pillow to make sure it really is an image
    (a renamed .exe or .html file is rejected).
  * It is cropped to a square, resized to 256 x 256 and saved as a new JPG
    with a random name, so the original file (and any hidden data in it) is never served.
"""
import os
import secrets

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_BYTES = 2 * 1024 * 1024
SIZE = 256


class PhotoError(ValueError):
    pass


def save_avatar(file_storage, folder, user_id):
    """Validate, crop, resize and save. Returns the new file name."""
    if file_storage is None or not file_storage.filename:
        raise PhotoError("Please choose a photo to upload.")
    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise PhotoError("Photo must be a JPG, PNG or WEBP image.")

    data = file_storage.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise PhotoError("Photo is too large (max 2 MB).")

    try:
        from io import BytesIO

        from PIL import Image, ImageOps, UnidentifiedImageError
    except ImportError:
        raise PhotoError("Photo upload needs the Pillow package: run  pip install Pillow")

    try:
        img = Image.open(BytesIO(data))
        img.verify()                              # is it a real image?
        img = Image.open(BytesIO(data))           # re-open after verify()
        img = ImageOps.exif_transpose(img)        # fix phone photos that are rotated
        img = img.convert("RGB")
        img = ImageOps.fit(img, (SIZE, SIZE), Image.LANCZOS)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise PhotoError("That file is not a valid image.")

    filename = f"u{user_id}_{secrets.token_hex(8)}.jpg"
    img.save(os.path.join(folder, filename), "JPEG", quality=88)
    return filename


def delete_avatar(folder, filename):
    if not filename:
        return
    path = os.path.join(folder, os.path.basename(filename))
    if os.path.isfile(path):
        os.remove(path)
