"""Keeps the knowledge base up to date with a Google Drive folder (and any file dropped in knowledge/).

Drive is optional. To turn it on, put these in .env:
    GOOGLE_DRIVE_FOLDER_ID=<the folder's id>        # the last part of the folder's URL
    GOOGLE_SERVICE_ACCOUNT_FILE=drive-key.json      # key of a service account the folder is shared with

Files from Drive are copied into knowledge/drive/, then the index picks them up like any other file.
"""

import asyncio
import io
import json
import os
import re
from datetime import datetime
from pathlib import Path

from sdr.knowledge import KNOWLEDGE_DIR, drive_configured, get_index, take_changes

DRIVE_DIR = KNOWLEDGE_DIR / "drive"
MANIFEST = DRIVE_DIR / ".manifest.json"  # remembers which Drive file became which local file
GOOGLE_DOC = "application/vnd.google-apps.document"
DOWNLOADABLE = {"application/pdf": ".pdf", "text/plain": ".txt", "text/markdown": ".md"}
SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}


def _drive_service():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    credentials = service_account.Credentials.from_service_account_file(
        os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"], scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def _safe_name(name: str) -> str:
    return re.sub(r"[^\w.\- ]", "_", name).strip()


def pull_from_drive(service=None) -> None:
    """Copy new and changed files from the Drive folder into knowledge/drive/, and delete the ones removed."""
    from googleapiclient.http import MediaIoBaseDownload

    service = service or _drive_service()
    folder = os.environ["GOOGLE_DRIVE_FOLDER_ID"].strip()
    DRIVE_DIR.mkdir(exist_ok=True)
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}

    listing = service.files().list(
        q=f"'{folder}' in parents and trashed = false",
        fields="files(id, name, mimeType, modifiedTime)",
        pageSize=200,
    ).execute()["files"]

    seen = set()
    for item in listing:
        mime = item["mimeType"]
        suffix = Path(item["name"]).suffix.lower()
        # Drive can label an uploaded .md file with an odd type, so the file extension counts too.
        if mime == GOOGLE_DOC:
            extension = ".txt"
        elif suffix in SUPPORTED_SUFFIXES:
            extension = suffix
        elif mime in DOWNLOADABLE:
            extension = DOWNLOADABLE[mime]
        else:
            continue  # sheets, images, etc. are not supported
        seen.add(item["id"])
        known = manifest.get(item["id"])
        if known and known["modified"] == item["modifiedTime"] and (DRIVE_DIR / known["local"]).exists():
            continue  # unchanged

        local = _safe_name(Path(item["name"]).stem) + extension
        if mime == GOOGLE_DOC:
            data = service.files().export(fileId=item["id"], mimeType="text/plain").execute()
        else:
            buffer = io.BytesIO()
            downloader = MediaIoBaseDownload(buffer, service.files().get_media(fileId=item["id"]))
            done = False
            while not done:
                _, done = downloader.next_chunk()
            data = buffer.getvalue()
        (DRIVE_DIR / local).write_bytes(data if isinstance(data, bytes) else data.encode())
        # Keep the time it was last edited in Drive, so the bot can tell which document is newer.
        edited = datetime.fromisoformat(item["modifiedTime"].replace("Z", "+00:00")).timestamp() if item["modifiedTime"][:1].isdigit() else None
        if edited:
            os.utime(DRIVE_DIR / local, (edited, edited))
        if known and known["local"] != local:
            (DRIVE_DIR / known["local"]).unlink(missing_ok=True)
        manifest[item["id"]] = {"local": local, "modified": item["modifiedTime"]}

    for file_id in set(manifest) - seen:  # deleted from Drive
        (DRIVE_DIR / manifest.pop(file_id)["local"]).unlink(missing_ok=True)
    MANIFEST.write_text(json.dumps(manifest))


async def sync_documents() -> list[str]:
    """Pull from Drive (if set up), update the index, and return what changed."""
    if drive_configured():
        await asyncio.to_thread(pull_from_drive)
    await get_index()
    return take_changes()
