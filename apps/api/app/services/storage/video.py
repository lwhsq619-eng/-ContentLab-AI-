from pathlib import Path


class VideoStorageService:
    def store(self, user_id: int, job_id: int, content: bytes, content_type: str) -> str:
        raise NotImplementedError


class LocalVideoStorageService(VideoStorageService):
    """把供应商返回的成片落到本机；RunningHub 的链接约 24 小时后过期，必须自己存。"""

    SIGNATURES = {
        "video/mp4": (".mp4", lambda content: len(content) >= 12 and content[4:8] == b"ftyp"),
        "video/webm": (".webm", lambda content: content[:4] == b"\x1aE\xdf\xa3"),
    }

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path("uploads/videos").resolve()

    def store(self, user_id: int, job_id: int, content: bytes, content_type: str) -> str:
        spec = self.SIGNATURES.get(content_type)
        if spec is None:
            raise ValueError(f"Unsupported provider video type: {content_type}")
        suffix, is_valid = spec
        if not is_valid(content):
            raise ValueError(f"Provider output is not a valid {suffix} container.")
        directory = self.root / str(user_id)
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / f"{job_id}{suffix}"
        target.write_bytes(content)
        return f"/api/v1/avatar-jobs/{job_id}/video"

    def resolve(self, user_id: int, job_id: int) -> Path:
        directory = self.root / str(user_id)
        for suffix, _ in self.SIGNATURES.values():
            candidate = directory / f"{job_id}{suffix}"
            if candidate.is_file():
                return candidate
        return directory / f"{job_id}.mp4"
