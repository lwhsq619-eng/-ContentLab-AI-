import os
from pathlib import Path

from app.core.errors import AppError


class LocalSourceStorageService:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()

    def resolve(self, user_id: int, upload_uri: str | None) -> Path | None:
        if upload_uri is None:
            return None
        parts = upload_uri.split("/")
        if len(parts) != 4 or parts[0] != "" or parts[1] != "uploads" or parts[2] != str(user_id):
            raise AppError(422, "invalid_source_path", "Source path must belong to the authenticated user.")
        filename = parts[3]
        if Path(filename).name != filename or filename in {"", ".", ".."}:
            raise AppError(422, "invalid_source_path", "Source path is invalid.")
        path = (self.root / str(user_id) / filename).resolve()
        if path.parent != (self.root / str(user_id)).resolve() or not path.is_file():
            raise AppError(404, "source_not_found", "Uploaded source was not found.")
        return path
