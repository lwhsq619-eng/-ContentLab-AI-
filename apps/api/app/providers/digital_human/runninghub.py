"""RunningHub 的 ComfyUI 工作流供应商：真人视频 + 音频 → HeyGem 换口型成片。

链路（官方 workflow API）：
1. POST /openapi/v2/media/upload/binary 上传视频与音频，拿到 fileName（相对路径）
2. POST /task/openapi/create 提交任务，nodeInfoList 把 fileName 填进 LoadVideo / LoadAudio 节点
3. POST /task/openapi/outputs 轮询，直到 SUCCESS 拿到 fileUrl
4. 立刻把成片下载回本地存储（RunningHub 的链接约 24 小时过期，不能直接当长期地址用）
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import httpx

from app.providers.digital_human.base import VideoGenerationResult
from app.providers.errors import ProviderError

logger = logging.getLogger(__name__)

UPLOAD_ROOT = Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()
VIDEO_SUFFIXES = {".mp4", ".mov", ".webm"}
AUDIO_SUFFIXES = {".mp3", ".wav", ".m4a", ".ogg"}

# /task/openapi/outputs 的返回码：0 成功、804 运行中、813 排队中、805 失败
CODE_SUCCESS = 0
CODE_RUNNING = 804
CODE_QUEUED = 813
CODE_FAILED = 805


class RunningHubDigitalHumanProvider:
    """调用 RunningHub 上已发布的 HeyGem 工作流。"""

    name = "runninghub-heygem"
    mode = "integrated"
    supports_script = False  # 还没有配音（TTS）工作流，只吃音频
    supports_audio = True
    background = True  # 一次生成要几分钟，必须放后台线程

    def __init__(
        self,
        api_key: str,
        workflow_id: str,
        base_url: str = "https://www.runninghub.cn",
        upload_root: Path | None = None,
        video_node: tuple[str, str] = ("1", "file"),
        audio_node: tuple[str, str] = ("2", "audio"),
        output_node: tuple[str, str] | None = ("4", "format"),
        output_format: str = "mp4",
        poll_seconds: float = 5.0,
        task_timeout_seconds: float = 900.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.workflow_id = str(workflow_id)
        self.base_url = base_url.rstrip("/")
        self.upload_root = upload_root or UPLOAD_ROOT
        self.video_node = video_node
        self.audio_node = audio_node
        self.output_node = output_node
        self.output_format = output_format
        self.poll_seconds = poll_seconds
        self.task_timeout_seconds = task_timeout_seconds
        self.transport = transport
        # 上传 + 排队 + 生成 + 下载，整体留出余量
        self.timeout_seconds = int(task_timeout_seconds) + 180

    # ---------------------------------------------------------------- public
    def generate_video(
        self,
        script: str,
        avatar_id: str,
        aspect_ratio: str,
        idempotency_key: str,
        source: dict | None = None,
        progress=None,
    ) -> VideoGenerationResult:
        data = source or {}
        mode = str(data.get("mode") or "script")
        if mode != "audio":
            raise ProviderError(
                self.name,
                "这条工作流只接受音频驱动；文案模式还没有接入配音生成，请先上传音频。",
                retryable=False,
            )

        video_file = self._local_asset(data.get("video_path"), "真人视频", VIDEO_SUFFIXES)
        audio_file = self._local_asset(data.get("audio_path"), "口播音频", AUDIO_SUFFIXES)

        started = time.monotonic()
        with self._client() as client:
            self._report(progress, 18, "provider_submission")
            video_name = self._upload(client, video_file, "video")
            self._report(progress, 24, "provider_submission")
            audio_name = self._upload(client, audio_file, "audio")
            self._report(progress, 30, "provider_submission")
            node_info = [
                {
                    "nodeId": self.video_node[0],
                    "fieldName": self.video_node[1],
                    "fieldValue": video_name,
                },
                {
                    "nodeId": self.audio_node[0],
                    "fieldName": self.audio_node[1],
                    "fieldValue": audio_name,
                },
            ]
            task_id, prompt_tips = self._create_task(client, node_info)
            if self._has_node_errors(prompt_tips):
                # SaveVideo 的 format 值可能不被接受：去掉它重提一次
                logger.warning(
                    "runninghub node_errors on submit, retry without output node: %s", prompt_tips
                )
                task_id, prompt_tips = self._create_task(
                    client, node_info, include_output=False
                )
            file_url = self._wait_for_result(client, task_id, progress=progress)
            self._report(progress, 88, "video_storage")
            content, content_type = self._download(client, file_url)

        # 以文件头为准认容器：HeyGem 输入 webm 时可能沿用 webm 容器
        if content[4:8] == b"ftyp":
            content_type = "video/mp4"
        elif content[:4] == b"\x1aE\xdf\xa3":
            content_type = "video/webm"
        else:
            raise ProviderError(
                self.name,
                f"供应商返回的成片格式无法识别（{content_type or '未知'}）。",
                retryable=False,
            )

        elapsed = round(time.monotonic() - started, 1)
        return VideoGenerationResult(
            provider=self.name,
            mode="real",
            video_bytes=content,
            content_type=content_type,
            metadata={
                "avatar": avatar_id,
                "aspect_ratio": aspect_ratio,
                "script": script,
                "input_mode": mode,
                "video_path": data.get("video_path"),
                "audio_path": data.get("audio_path"),
                "video_duration_ms": data.get("video_duration_ms"),
                "runninghub_task_id": task_id,
                "runninghub_workflow_id": self.workflow_id,
                "runninghub_source_video": video_name,
                "runninghub_source_audio": audio_name,
                "runninghub_elapsed_seconds": elapsed,
                "notice": "已完成口型替换，成片已保存到本机存储。",
            },
            demo=False,
        )

    # --------------------------------------------------------------- helpers
    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(120.0, connect=20.0),
            transport=self.transport,
            headers={"Authorization": f"Bearer {self.api_key}"},
        )

    def _local_asset(self, uri: object, label: str, suffixes: set[str]) -> Path:
        raw = str(uri or "").strip()
        if not raw.startswith("/uploads/"):
            raise ProviderError(self.name, f"{label}路径不合法。", retryable=False)
        relative = raw[len("/uploads/") :]
        if "/" not in relative:
            raise ProviderError(self.name, f"{label}路径不合法。", retryable=False)
        user_part, name = relative.split("/", 1)
        if not user_part.isdigit() or Path(name).name != name:
            raise ProviderError(self.name, f"{label}路径不合法。", retryable=False)
        path = self.upload_root / user_part / name
        if path.suffix.lower() not in suffixes:
            raise ProviderError(self.name, f"{label}格式不支持：{path.suffix}", retryable=False)
        if not path.is_file():
            raise ProviderError(self.name, f"{label}文件已不存在，请重新上传。", retryable=False)
        return path

    def _upload(self, client: httpx.Client, path: Path, kind: str) -> str:
        content_type = {
            ".mp4": "video/mp4",
            ".mov": "video/quicktime",
            ".webm": "video/webm",
            ".mp3": "audio/mpeg",
            ".wav": "audio/wav",
            ".m4a": "audio/mp4",
            ".ogg": "audio/ogg",
        }.get(path.suffix.lower(), "application/octet-stream")
        with path.open("rb") as handle:
            response = client.post(
                "/openapi/v2/media/upload/binary",
                files={"file": (path.name, handle, content_type)},
                data={"apiKey": self.api_key, "fileType": "input", "type": kind},
            )
        payload = self._json(response, f"上传{kind}失败")
        if payload.get("code") not in (0, None):
            raise ProviderError(self.name, f"上传{kind}失败：{payload.get('msg')}", retryable=False)
        file_name = (payload.get("data") or {}).get("fileName")
        if not file_name:
            raise ProviderError(self.name, f"上传{kind}没有返回 fileName。", retryable=False)
        return str(file_name)

    def _create_task(
        self, client: httpx.Client, node_info: list[dict], *, include_output: bool = True
    ) -> tuple[str, dict]:
        body = {
            "apiKey": self.api_key,
            "workflowId": self.workflow_id,
            "nodeInfoList": node_info,
        }
        if include_output and self.output_node and self.output_format:
            body["nodeInfoList"] = node_info + [
                {
                    "nodeId": self.output_node[0],
                    "fieldName": self.output_node[1],
                    "fieldValue": self.output_format,
                }
            ]
        response = client.post("/task/openapi/create", json=body)
        payload = self._json(response, "提交任务失败")
        if payload.get("code") != 0:
            raise ProviderError(
                self.name,
                self._submit_error_message(payload),
                retryable=False,
            )
        data = payload.get("data") or {}
        task_id = data.get("taskId")
        if not task_id:
            raise ProviderError(self.name, "提交任务没有返回 taskId。", retryable=False)
        prompt_tips = data.get("promptTips") or {}
        if isinstance(prompt_tips, str):
            try:
                import json

                prompt_tips = json.loads(prompt_tips)
            except ValueError:
                prompt_tips = {}
        return str(task_id), prompt_tips

    @staticmethod
    def _submit_error_message(payload: dict) -> str:
        code = payload.get("code")
        raw = str(payload.get("msg") or "").strip()
        if code == 821:
            return (
                "RunningHub 账户的付费积分为 0：API 调用只认付费积分，免费/活动积分不能用（网页里手动跑会扣活动积分，"
                "走接口就不行）。请到 RunningHub 充值后再试；这次没有生成，点数已退回。"
            )
        if code in (819, 820):
            return f"RunningHub 额度不足（code={code}）：{raw}；这次没有生成，点数已退回。"
        if code == 810:
            return (
                "RunningHub 找不到这条工作流：workflowId 对应的流程没保存、已删除，或者它在你另一个账号/团队空间里。"
                "请在工作台把这条工作流「保存」一次，再从地址栏复制 workflowId 发我；这次没有生成，点数已退回。"
            )
        if code == 401:
            return "RunningHub 的 API Key 无效或已过期，请在 .env 里换一个有效的 Key。"
        return f"提交任务失败：{raw}（code={code}）"

    @staticmethod
    def _has_node_errors(prompt_tips: dict) -> bool:
        return bool((prompt_tips or {}).get("node_errors"))

    def _wait_for_result(self, client: httpx.Client, task_id: str, progress=None) -> str:
        deadline = time.monotonic() + self.task_timeout_seconds
        last_status = "unknown"
        percent = 32
        while time.monotonic() < deadline:
            response = client.post(
                "/task/openapi/outputs", json={"apiKey": self.api_key, "taskId": task_id}
            )
            payload = self._json(response, "查询任务状态失败")
            code = payload.get("code")
            if code == CODE_SUCCESS:
                for item in payload.get("data") or []:
                    url = item.get("fileUrl")
                    if url and str(url).lower().split("?")[0].endswith((".mp4", ".webm", ".mov")):
                        return str(url)
                raise ProviderError(self.name, "任务成功但没有返回视频文件。", retryable=False)
            if code == CODE_FAILED:
                reason = (payload.get("data") or {}).get("failedReason") or {}
                message = reason.get("exception_message") or payload.get("msg") or "任务失败"
                node_name = reason.get("node_name") or "unknown"
                raise ProviderError(self.name, f"节点 {node_name} 失败：{message}", retryable=False)
            if code not in (CODE_RUNNING, CODE_QUEUED, None):
                last_status = f"code={code} {payload.get('msg') or ''}".strip()
                logger.warning("runninghub unexpected status %s for task %s", last_status, task_id)
            else:
                # 排队时不涨，跑起来才慢慢往前推，避免进度条「假跑」
                if code == CODE_RUNNING:
                    percent = min(84, percent + 4)
                    self._report(progress, percent, "lip_sync_and_video_composition")
                else:
                    self._report(progress, percent, "audio_alignment")
            time.sleep(self.poll_seconds)
        raise ProviderError(
            self.name,
            f"等待成片超时（{int(self.task_timeout_seconds)} 秒，最后状态 {last_status}）。",
            retryable=False,
        )

    def _download(self, client: httpx.Client, url: str) -> tuple[bytes, str]:
        """CDN 刚生成完文件时会短暂返回 400/403/404，这里自己重试，不把任务判死。"""
        delays = (2, 3, 5, 8, 12, 15)
        last_status = None
        for attempt, delay in enumerate(delays, start=1):
            response = client.get(url, follow_redirects=True)
            if response.status_code == 200:
                content_type = (response.headers.get("content-type") or "video/mp4").split(";")[0].strip()
                return response.content, content_type
            last_status = response.status_code
            if response.status_code < 500 and response.status_code not in (400, 403, 404, 408, 429):
                break
            logger.info(
                "runninghub download attempt %s got HTTP %s, retrying in %ss",
                attempt, response.status_code, delay,
            )
            time.sleep(delay)
        raise ProviderError(
            self.name,
            f"成片已经生成，但从 RunningHub 下载失败（HTTP {last_status}）。可以到 RunningHub 工作台直接下载这条结果，"
            "或点重试重新生成。",
            retryable=False,
        )

    @staticmethod
    def _report(progress, percent: int, stage: str) -> None:
        if progress is None:
            return
        try:
            progress(percent, stage)
        except Exception:  # noqa: BLE001 进度上报失败不能影响出片
            logger.warning("runninghub progress callback failed", exc_info=True)

    def _json(self, response: httpx.Response, action: str) -> dict:
        if response.status_code >= 400:
            raise ProviderError(self.name, f"{action}：HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError(self.name, f"{action}：返回内容不是 JSON") from exc
