"""Pull one private website revision from the staging Django staff workspace."""
import base64
from http.client import HTTPException
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.error import HTTPError
from urllib.parse import urlsplit
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile

from run_website_build_agent import STATIC_SUFFIXES, build_workspace, prepare_workspace
from website_revision_images import IMAGE_INSTRUCTIONS, configured_image_model, fulfill_image_requests

MAX_BUNDLE = 6 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def configured_transport():
    url = os.environ.get("WEBSITE_DRAFT_WORKER_URL", "").rstrip("/")
    if not url:
        return None
    address = urlsplit(url)
    if address.scheme != "https" or not address.hostname or address.username or address.password or address.query or address.fragment:
        raise ValueError("Configure an HTTPS staging draft worker URL.")
    credential_dir = os.environ.get("CREDENTIALS_DIRECTORY")
    if not credential_dir:
        raise ValueError("Load the website-draft-worker-token systemd credential.")
    token = (Path(credential_dir) / "website-draft-worker-token").read_text().strip()
    if len(token) < 32:
        raise ValueError("The staging draft worker credential is too short.")
    return url, token


def post(transport, endpoint, data=b"", outcome=None):
    url, token = transport
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"}
    if outcome:
        headers["X-Draft-Outcome"] = outcome
    req = Request(f"{url}/{endpoint}/", method="POST", data=data, headers=headers)
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        return response.read(2 * MAX_BUNDLE) if response.status != 204 else None


def export_bundle(workspace):
    stream = BytesIO()
    with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
        files = [workspace / "review/qa.md"]
        files.extend((workspace / "site").rglob("*"))
        for file in files:
            if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(workspace):
                continue
            name = file.relative_to(workspace).as_posix()
            if name == "review/qa.md" or file.suffix.lower() in STATIC_SUFFIXES:
                archive.write(file, name)
    if stream.tell() > MAX_BUNDLE:
        raise ValueError("Draft exceeds the upload size limit.")
    return stream.getvalue()


def initial_baseline(root, template_id):
    if not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", template_id):
        raise ValueError("Invalid website template.")
    generator = Path(__file__).resolve().with_name("create-customer-website.mjs")
    subprocess.run(
        ["node", str(generator), template_id, "initial-draft"],
        cwd=root,
        check=True,
        timeout=30,
        capture_output=True,
    )
    return root / "customer-sites" / "initial-draft"


def run_remote_revision(transport, queue, executable):
    try:
        response = post(transport, "claim")
        if response is None:
            return
        job = json.loads(response)
        job_id = str(UUID(job["id"]))
    except (OSError, ValueError, KeyError, HTTPException):
        print("Could not check staging website revisions.", flush=True)
        return

    print(f"Revision {job_id}: running", flush=True)
    outcome, data = "failed", b""
    try:
        with tempfile.TemporaryDirectory(prefix="revision-", dir=queue) as directory:
            root = Path(directory)
            brief = root / "brief.json"
            brief.write_text(json.dumps(job["brief"]), encoding="utf-8")
            if "template_id" in job:
                baseline = initial_baseline(root, job["template_id"])
            else:
                baseline = root / "inputs"
                with ZipFile(BytesIO(base64.b64decode(job["base"], validate=True))) as archive:
                    for member in archive.infolist():
                        if member.is_dir() or not member.filename.startswith("site/"):
                            continue
                        target = (baseline / member.filename.removeprefix("site/")).resolve()
                        if not target.is_relative_to(baseline):
                            raise ValueError("Invalid baseline location.")
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(archive.read(member))
            workspace = prepare_workspace(brief, baseline, root)
            allow_images = job["brief"].get("generate_images") is True
            model = configured_image_model() if allow_images else ""
            if allow_images and not model:
                raise ValueError("Image generation is not configured on this worker.")
            if build_workspace(workspace, executable, IMAGE_INSTRUCTIONS if model else "") == 0:
                fulfill_image_requests(workspace, model)
                data = export_bundle(workspace)
                outcome = "ready"
    except (OSError, ValueError, KeyError, RuntimeError, HTTPException, IndexError, TypeError, subprocess.SubprocessError):
        print(f"Revision {job_id}: build or packaging failed", flush=True)

    for attempt in range(3):
        try:
            post(transport, f"{job_id}/finish", data, outcome)
            print(f"Revision {job_id}: {outcome}", flush=True)
            return
        except HTTPError as exc:
            if exc.code == 400 and outcome == "ready":
                data, outcome = b"", "failed"
            elif exc.code < 500:
                break
        except (OSError, HTTPException):
            pass
        if attempt < 2:
            time.sleep(5)
    print(f"Revision {job_id}: could not return result to staging", flush=True)
