import json
import os
import zipfile
import tempfile
from typing import Tuple
from pathlib import Path

ALLOWED_EXTENSIONS = {"zip"}
REQUIRED_MANIFEST_FIELDS = {"name", "slug", "version"}

def is_allowed_filename(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def _find_manifest(z: zipfile.ZipFile) -> str:
    # Look for manifest.json in the root first, then anywhere
    names = z.namelist()
    # prefer exact 'manifest.json' at root
    for n in names:
        if n.rstrip("/") == "manifest.json":
            return n
    # fallback: any file named manifest.json
    for n in names:
        if n.lower().endswith("/manifest.json") or n.lower().endswith("manifest.json"):
            return n
    return ""

def validate_and_extract_zip(uploaded_zip_path: str, target_base_dir: str) -> Tuple[str, dict]:
    """
    Validate that uploaded_zip_path is a zip that contains a manifest.json with required fields,
    extract to a new directory under target_base_dir and return (extracted_dir, manifest_dict).

    Raises ValueError on validation errors.
    """
    if not zipfile.is_zipfile(uploaded_zip_path):
        raise ValueError("File is not a valid zip archive")

    with zipfile.ZipFile(uploaded_zip_path, "r") as z:
        manifest_name = _find_manifest(z)
        if not manifest_name:
            raise ValueError("manifest.json not found in module zip")

        try:
            with z.open(manifest_name) as mf:
                manifest = json.load(mf)
        except Exception as exc:
            raise ValueError(f"Failed to parse manifest.json: {exc}")

        missing = REQUIRED_MANIFEST_FIELDS - set(manifest.keys())
        if missing:
            raise ValueError(f"manifest.json missing required fields: {missing}")

        # sanitize slug -> folder name
        slug = manifest.get("slug").strip()
        if not slug:
            raise ValueError("manifest.json 'slug' must be a non-empty string")
        # allow only safe characters
        safe_slug = "".join(c for c in slug if c.isalnum() or c in ("-", "_")).strip("-_")
        if not safe_slug:
            raise ValueError("manifest.json slug is invalid after sanitization")

        # prepare extraction directory (unique if exists)
        os.makedirs(target_base_dir, exist_ok=True)
        target_dir = os.path.join(target_base_dir, safe_slug)
        if os.path.exists(target_dir):
            # append timestamp to avoid clobbering existing module directory
            import time
            target_dir = f"{target_dir}_{int(time.time())}"
        os.makedirs(target_dir, exist_ok=True)

        # Extract all to target_dir
        try:
            z.extractall(target_dir)
        except Exception as exc:
            # cleanup on failure
            try:
                if os.path.exists(target_dir):
                    import shutil
                    shutil.rmtree(target_dir)
            except Exception:
                pass
            raise ValueError(f"Failed to extract zip archive: {exc}")

    # Return manifest and extracted dir
    return target_dir, manifest
