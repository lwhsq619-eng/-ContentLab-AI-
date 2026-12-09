"""RunningHub AI App 执行器：上传素材 → 提交应用 → 轮询 → 把结果下载回本地。

和 digital_human/runninghub.py 的区别：那边走「工作流」接口，这里走
`/openapi/v2/run/ai-app/{id}`（已发布应用），节点映射写在 ai_app_catalog.py。
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import httpx

from app.providers.errors import ProviderError
from app.services.ai_app_catalog import resolve

logger = logging.getLogger(__name__)

UPLOAD_ROOT = Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()
OUTPUT_ROOT = Path("jobs/ai-apps").resolve()
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_SUFFIXES = {".mp3", ".wav", ".m4a", ".ogg"}
VIDEO_SUFFIXES = {".mp4", ".webm", ".mov"}

MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
}


def _clean_url(value: object) -> str:
    """结果地址可能带 HTML 转义或首尾空白，先还原成真实 URL。"""
    return str(value or "").replace("&amp;", "&").strip()


def _output_suffix(item: dict) -> str:
    """结果文件后缀：优先 outputType，其次看 URL，最后按视频/图片兜底。"""
    candidates = []
    raw = str(item.get("outputType") or "").lower().strip(".")
    candidates.append(raw)
    path = str(item.get("url") or "").split("?")[0]
    candidates.append(path.rsplit(".", 1)[-1].lower())
    for value in candidates:
        if value in {"mp4", "webm", "mov", "png", "jpg", "jpeg", "webp"}:
            return "jpg" if value == "jpeg" else value
    return "mp4" if raw in {"video", "mp4"} else "png"


def _local_file(uri: str, user_id: int, suffixes: set[str], label: str) -> Path:
    prefix = f"/uploads/{user_id}/"
    if not uri.startswith(prefix):
        raise ProviderError("runninghub-ai-app", f"{label}不属于当前账号。", retryable=False)
    name = uri[len(prefix):]
    if not name or Path(name).name != name:
        raise ProviderError("runninghub-ai-app", f"{label}路径不合法。", retryable=False)
    path = UPLOAD_ROOT / str(user_id) / name
    if not path.is_file():
        raise ProviderError("runninghub-ai-app", f"{label}文件已不存在，请重新上传。", retryable=False)
    if path.suffix.lower() not in suffixes:
        raise ProviderError("runninghub-ai-app", f"{label}格式不支持：{path.suffix}", retryable=False)
    return path


class RunningHubAIAppRunner:
    def __init__(self, api_key: str, base_url: str = "https://www.runninghub.cn") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    # ------------------------------------------------------------------ run
    def run(self, app_id: str, user_id: int, values: dict, job_id: int, progress=None) -> dict:
        app = resolve(app_id)
        client = httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(180.0, connect=20.0),
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        try:
            node_info: list[dict] = []
            self._report(progress, 6, "ai_app_upload")
            uploaded = 0
            for field in app["fields"]:
                raw = str(values.get(field["key"]) or field.get("default") or "").strip()
                if not raw:
                    if field["required"]:
                        raise ProviderError(
                            "runninghub-ai-app", f"缺少必填项：{field['label']}", retryable=False
                        )
                    continue
                if field["type"] in {"image", "audio"}:
                    suffixes = IMAGE_SUFFIXES if field["type"] == "image" else AUDIO_SUFFIXES
                    path = _local_file(raw, user_id, suffixes, field["label"])
                    raw = self._upload(client, path)
                    uploaded += 1
                    self._report(progress, min(16, 6 + uploaded * 4), "ai_app_upload")
                node_info.append(
                    {
                        "nodeId": field["node"][0],
                        "fieldName": field["node"][1],
                        "fieldValue": raw,
                        "description": field["label"],
                    }
                )

            for constant in app.get("constants", []):
                node_info.append(
                    {
                        "nodeId": constant["node"][0],
                        "fieldName": constant["node"][1],
                        "fieldValue": constant["value"],
                        "description": constant["node"][1],
                    }
                )

            self._report(progress, 20, "ai_app_submit")
            task_id = self._submit(client, app, node_info)
            self._report(progress, 24, "ai_app_queued")
            results = self._wait(client, app, task_id, progress)
            self._report(progress, 90, "ai_app_download")
            remote = [_clean_url(item.get("url")) for item in results if item.get("url")]
            download_error = ""
            try:
                files = self._download_all(client, app_id, user_id, job_id, results)
            except ProviderError as exc:
                # 片子已经生成出来了，只是没能存到本机：任务算成功，前端改为直接播远端地址。
                if not remote:
                    raise
                logger.warning("ai-app download failed job_id=%s error=%s", job_id, exc)
                files = []
                download_error = str(exc)
            return {
                "task_id": task_id,
                "output_kind": app["output_kind"],
                "files": files,
                "remote": remote,
                "download_error": download_error,
            }
        finally:
            client.close()

    # -------------------------------------------------------------- helpers
    def _upload(self, client: httpx.Client, path: Path) -> str:
        media_type = MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
        with path.open("rb") as handle:
            response = client.post(
                "/openapi/v2/media/upload/binary",
                files={"file": (path.name, handle, media_type)},
                data={"apiKey": self.api_key, "fileType": "input"},
            )
        payload = self._json(response, "上传素材失败")
        if payload.get("code") not in (0, None):
            raise ProviderError(
                "runninghub-ai-app", f"上传素材失败：{payload.get('msg')}", retryable=False
            )
        name = (payload.get("data") or {}).get("fileName")
        if not name:
            raise ProviderError("runninghub-ai-app", "上传素材没有返回 fileName。", retryable=False)
        return str(name)

    def _submit(self, client: httpx.Client, app: dict, node_info: list[dict]) -> str:
        response = client.post(
            f"/openapi/v2/run/ai-app/{app['webapp_id']}",
            json={
                "nodeInfoList": node_info,
                "instanceType": app["instance_type"],
                "usePersonalQueue": "false",
            },
        )
        payload = self._json(response, "提交应用失败")
        error_code = str(payload.get("errorCode") or "").strip()
        if error_code:
            raise ProviderError(
                "runninghub-ai-app", self._submit_error(error_code, payload), retryable=False
            )
        task_id = payload.get("taskId")
        if not task_id:
            raise ProviderError("runninghub-ai-app", "提交应用没有返回 taskId。", retryable=False)
        return str(task_id)

    @staticmethod
    def _submit_error(code: str, payload: dict) -> str:
        message = str(payload.get("errorMessage") or "").strip()
        if code == "1101":
            return "节点参数不匹配：这条应用的输入可能改版了，请重新核对参数映射。本次未生成，点数已退回。"
        if code == "803":
            return f"节点参数对不上（{message}）。本次未生成，点数已退回。"
        if code in {"819", "820", "821"}:
            return f"RunningHub 额度不足（{code}）：{message}。本次未生成，点数已退回。"
        if code == "401":
            return "RunningHub 的 API Key 无效或已过期。"
        if code == "421":
            return "RunningHub 同一账号同一时间只能跑一个任务，当前还有别的任务在跑，请等它结束后再点生成。"
        return f"提交失败：{message or '未知错误'}（code={code}）"

    def _wait(self, client: httpx.Client, app: dict, task_id: str, progress=None) -> list[dict]:
        deadline = time.monotonic() + float(app["timeout_seconds"])
        percent = 26
        last = ""
        while time.monotonic() < deadline:
            payload = self._json(
                client.post("/openapi/v2/query", json={"taskId": task_id}), "查询任务状态失败"
            )
            status = str(payload.get("status") or "").upper()
            last = status or last
            if status == "SUCCESS":
                results = payload.get("results") or []
                if not results:
                    raise ProviderError("runninghub-ai-app", "任务成功但没有返回文件。", retryable=False)
                return results
            if status == "FAILED":
                reason = payload.get("failedReason") or {}
                message = reason.get("exception_message") or payload.get("errorMessage") or "任务失败"
                node = reason.get("node_name") or "unknown"
                raise ProviderError(
                    "runninghub-ai-app", f"节点 {node} 失败：{message}", retryable=False
                )
            percent = min(86, percent + 3)
            self._report(progress, percent, "ai_app_running")
            time.sleep(5)
        raise ProviderError(
            "runninghub-ai-app", f"等待成片超时（最后状态 {last or '未知'}）。", retryable=False
        )

    def _download_all(
        self, client: httpx.Client, app_id: str, user_id: int, job_id: int, results: list[dict]
    ) -> list[dict]:
        directory = OUTPUT_ROOT / str(user_id) / app_id / str(job_id)
        directory.mkdir(parents=True, exist_ok=True)
        files: list[dict] = []
        for index, item in enumerate(results):
            url = _clean_url(item.get("url"))
            if not url:
                continue
            suffix = _output_suffix(item)
            content = self._download(str(url))
            name = f"{index + 1:02d}.{suffix}"
            (directory / name).write_bytes(content)
            files.append(
                {
                    "index": index,
                    "name": name,
                    "kind": "video" if f".{suffix}" in VIDEO_SUFFIXES else "image",
                }
            )
        if not files:
            raise ProviderError("runninghub-ai-app", "结果里没有可下载的文件。", retryable=False)
        return files

    def _download(self, url: str) -> bytes:
        # 关键：结果地址是带签名的对象存储直链，不能带 RunningHub 的 Authorization 头，
        # 否则 CDN 会把「签名 + 额外鉴权头」判成非法请求直接 400。这里用干净 client 单独下载。
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
            "Accept": "*/*",
        }
        last = None
        with httpx.Client(timeout=httpx.Timeout(300.0, connect=20.0), follow_redirects=True) as clean:
            for delay in (2, 3, 5, 8, 12):
                try:
                    response = clean.get(url, headers=headers)
                except httpx.HTTPError as exc:
                    last = str(exc)
                    time.sleep(delay)
                    continue
                if response.status_code == 200 and response.content:
                    return response.content
                last = response.status_code
                time.sleep(delay)
        logger.warning("ai-app download failed url=%s last=%s", url.split("?")[0], last)
        raise ProviderError(
            "runninghub-ai-app",
            f"结果已生成但下载失败（{last}）。",
            retryable=False,
        )
    @staticmethod
    def _report(progress, percent: int, stage: str) -> None:
        if progress is None:
            return
        try:
            progress(percent, stage)
        except Exception:  # noqa: BLE001
            logger.warning("ai-app progress callback failed", exc_info=True)

    @staticmethod
    def _json(response: httpx.Response, action: str) -> dict:
        if response.status_code >= 400:
            raise ProviderError("runninghub-ai-app", f"{action}：HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError("runninghub-ai-app", f"{action}：返回内容不是 JSON") from exc


def resolve_output(user_id: int, app_id: str, job_id: int, name: str) -> Path:
    if Path(name).name != name:
        raise FileNotFoundError(name)
    path = OUTPUT_ROOT / str(user_id) / app_id / str(job_id) / name
    if not path.is_file():
        raise FileNotFoundError(name)
    return path
