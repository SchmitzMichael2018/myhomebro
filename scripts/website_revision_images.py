"""Generate the requested illustrative assets outside the Codex sandbox."""

import base64
import json
import os
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_IMAGES = 3
MAX_IMAGE_BYTES = 1024 * 1024
IMAGE_ENDPOINT = "https://api.openai.com/v1/images/generations"
IMAGE_INSTRUCTIONS = """
Only when staff explicitly asks for newly generated photos or illustrations,
write image-requests.json at the workspace root. Use a JSON list of up to
three objects, each containing a filename and a description. Filenames must
match generated-<lowercase-hyphenated-name>.webp. Reference those files under
assets/ in the HTML, with descriptive alt text and a visible illustrative
image label. Leave their files unwritten for the image generator. Descriptions
must contain only visual details for fictional scenes, with no customer names,
addresses, contact details, identifying data, or claims of completed work.
Mention in review/qa.md that the generated images require visual staff review.
Omit the manifest entirely on revisions that do not request generated images.
"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def configured_image_model():
    return os.environ.get("WEBSITE_DRAFT_IMAGE_MODEL", "").strip()


def generate_photo(model, description):
    key = os.environ.get("CODEX_API_KEY", "")
    if not key:
        raise ValueError("Staging image generation credential is missing.")
    data = json.dumps({
        "model": model,
        "prompt": (
            "Create a realistic illustrative photograph of a fictional scene. "
            "Exclude people, logos, house numbers, watermarks, and written text. "
            f"Visual description: {description}"
        ),
        "size": "1536x1024",
        "quality": "medium",
        "output_format": "webp",
        "output_compression": 75,
        "n": 1,
    }).encode()
    req = Request(
        IMAGE_ENDPOINT, data=data,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with build_opener(NoRedirect()).open(req, timeout=120) as response:
        payload = json.loads(response.read(2 * MAX_IMAGE_BYTES))
    image = base64.b64decode(payload["data"][0]["b64_json"], validate=True)
    if (len(image) > MAX_IMAGE_BYTES or len(image) < 12
            or image[:4] != b"RIFF" or image[8:12] != b"WEBP"):
        raise ValueError("The image service did not return a supported WebP.")
    return image


def fulfill_image_requests(workspace, model):
    manifest = workspace / "image-requests.json"
    if not manifest.exists():
        return
    if not model or manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 8192:
        raise ValueError("Invalid or disabled image generation request.")
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_IMAGES:
        raise ValueError("Request between one and three images.")

    assets = workspace / "site" / "assets"
    if assets.resolve() != assets:
        raise ValueError("The generated image directory must be local to the draft.")
    requests = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"filename", "description"}:
            raise ValueError("Each image needs a filename and visual description.")
        name, description = entry["filename"], entry["description"]
        if (not isinstance(name, str) or not re.fullmatch(r"generated-[a-z0-9-]{1,64}\.webp", name)
                or name in requests or (assets / name).is_symlink() or (assets / name).exists()
                or not isinstance(description, str) or not 1 <= len(description.strip()) <= 600):
            raise ValueError("The image manifest contains an invalid or duplicate request.")
        requests[name] = description.strip()

    assets.mkdir(parents=True, exist_ok=True)
    for name, description in requests.items():
        (assets / name).write_bytes(generate_photo(model, description))
