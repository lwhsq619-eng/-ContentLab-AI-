import json

import httpx
import pytest

from app.providers.digital_human.runninghub import RunningHubDigitalHumanProvider
from app.providers.errors import ProviderError

MP4_BODY = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00" + b"\x00" * 128
WAV_BODY = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32


def _assets(tmp_path):
    user_dir = tmp_path / "1"
    user_dir.mkdir(parents=True, exist_ok=True)
    (user_dir / "talent.mp4").write_bytes(MP4_BODY)
    (user_dir / "voice.wav").write_bytes(WAV_BODY)
    return {
        "mode": "audio",
        "video_path": "/uploads/1/talent.mp4",
        "audio_path": "/uploads/1/voice.wav",
        "video_duration_ms": 5200,
    }


def _provider(tmp_path, handler, **overrides):
    options = {
        "api_key": "test-key",
        "workflow_id": "2129224401936801793",
        "upload_root": tmp_path,
        "poll_seconds": 0,
        "task_timeout_seconds": 5,
        "transport": httpx.MockTransport(handler),
    }
    options.update(overrides)
    return RunningHubDigitalHumanProvider(**options)


def test_upload_submit_poll_and_download(tmp_path):
    seen = {"uploads": 0, "create": [], "polls": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/openapi/v2/media/upload/binary"):
            seen["uploads"] += 1
            name = f"openapi/upload-{seen['uploads']}.bin"
            return httpx.Response(200, json={"code": 0, "data": {"fileName": name}})
        if path.endswith("/task/openapi/create"):
            body = json.loads(request.content)
            seen["create"].append(body)
            return httpx.Response(200, json={"code": 0, "data": {"taskId": "999"}})
        if path.endswith("/task/openapi/outputs"):
            seen["polls"] += 1
            if seen["polls"] < 2:
                return httpx.Response(200, json={"code": 813, "msg": "QUEUED"})
            return httpx.Response(
                200,
                json={
                    "code": 0,
                    "data": [{"fileUrl": "https://cdn.example.com/out/final.mp4", "fileType": "mp4"}],
                },
            )
        if path.endswith("/final.mp4"):
            return httpx.Response(200, content=MP4_BODY, headers={"content-type": "video/mp4"})
        return httpx.Response(404, json={"code": 404})

    provider = _provider(tmp_path, handler)
    result = provider.generate_video(
        script="",
        avatar_id="uploaded",
        aspect_ratio="9:16",
        idempotency_key="k-1",
        source=_assets(tmp_path),
    )

    assert result.demo is False
    assert result.content_type == "video/mp4"
    assert result.video_bytes == MP4_BODY
    assert result.metadata["runninghub_task_id"] == "999"
    assert seen["uploads"] == 2

    body = seen["create"][0]
    assert body["workflowId"] == "2129224401936801793"
    nodes = {item["nodeId"]: item for item in body["nodeInfoList"]}
    assert nodes["1"]["fieldName"] == "file"
    assert nodes["1"]["fieldValue"] == "openapi/upload-1.bin"
    assert nodes["2"]["fieldName"] == "audio"
    assert nodes["2"]["fieldValue"] == "openapi/upload-2.bin"
    assert nodes["4"]["fieldValue"] == "mp4"


def test_node_failure_is_not_retried(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/openapi/v2/media/upload/binary"):
            return httpx.Response(200, json={"code": 0, "data": {"fileName": "openapi/x.bin"}})
        if path.endswith("/task/openapi/create"):
            return httpx.Response(200, json={"code": 0, "data": {"taskId": "42"}})
        return httpx.Response(
            200,
            json={
                "code": 805,
                "msg": "FAILED",
                "data": {
                    "failedReason": {
                        "node_name": "RH_HeyGemNode",
                        "exception_message": "audio too short",
                    }
                },
            },
        )

    provider = _provider(tmp_path, handler)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate_video("", "uploaded", "9:16", "k-2", source=_assets(tmp_path))

    assert "audio too short" in str(excinfo.value)
    assert excinfo.value.retryable is False


def test_script_mode_is_rejected_before_any_network_call(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover - 不应被调用
        raise AssertionError("script 模式不应该发起网络请求")

    provider = _provider(tmp_path, handler)
    payload = _assets(tmp_path) | {"mode": "script"}
    with pytest.raises(ProviderError) as excinfo:
        provider.generate_video("文案", "uploaded", "9:16", "k-3", source=payload)

    assert excinfo.value.retryable is False
    assert "音频" in str(excinfo.value)


def test_paid_credit_exhausted_error_is_actionable(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/openapi/v2/media/upload/binary"):
            return httpx.Response(200, json={"code": 0, "data": {"fileName": "openapi/z.bin"}})
        return httpx.Response(
            200,
            json={
                "code": 821,
                "msg": "付费积分余额不足，消费级 API 调用仅支持使用付费积分，免费积分不可用于 API 调用",
            },
        )

    provider = _provider(tmp_path, handler)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate_video("", "uploaded", "9:16", "k-5", source=_assets(tmp_path))

    message = str(excinfo.value)
    assert "付费积分" in message
    assert "充值" in message
    assert excinfo.value.retryable is False


def test_missing_or_unsaved_workflow_is_explained(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/openapi/v2/media/upload/binary"):
            return httpx.Response(200, json={"code": 0, "data": {"fileName": "openapi/w.bin"}})
        return httpx.Response(
            200, json={"code": 810, "msg": "WORKFLOW_NOT_SAVED_OR_NOT_RUNNING"}
        )

    provider = _provider(tmp_path, handler)
    with pytest.raises(ProviderError) as excinfo:
        provider.generate_video("", "uploaded", "9:16", "k-6", source=_assets(tmp_path))

    message = str(excinfo.value)
    assert "保存" in message and "workflowId" in message
    assert excinfo.value.retryable is False


def test_node_errors_on_submit_retry_without_output_format(tmp_path):
    created = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/openapi/v2/media/upload/binary"):
            return httpx.Response(200, json={"code": 0, "data": {"fileName": "openapi/y.bin"}})
        if path.endswith("/task/openapi/create"):
            body = json.loads(request.content)
            created.append(body)
            if len(created) == 1:
                return httpx.Response(
                    200,
                    json={
                        "code": 0,
                        "data": {
                            "taskId": "1",
                            "promptTips": json.dumps(
                                {"node_errors": {"4": {"error": "value not in list"}}}
                            ),
                        },
                    },
                )
            return httpx.Response(200, json={"code": 0, "data": {"taskId": "2"}})
        if path.endswith("/task/openapi/outputs"):
            return httpx.Response(
                200,
                json={"code": 0, "data": [{"fileUrl": "https://cdn.example.com/final.mp4"}]},
            )
        return httpx.Response(200, content=MP4_BODY, headers={"content-type": "video/mp4"})

    provider = _provider(tmp_path, handler)
    result = provider.generate_video("", "uploaded", "9:16", "k-4", source=_assets(tmp_path))

    assert result.metadata["runninghub_task_id"] == "2"
    assert [len(body["nodeInfoList"]) for body in created] == [3, 2]


def test_download_retries_when_cdn_is_not_ready(tmp_path, monkeypatch):
    """CDN 刚生成完文件会短暂 400，必须自己重试，不能把已经出的片判成失败。"""
    monkeypatch.setattr("app.providers.digital_human.runninghub.time.sleep", lambda _s: None)
    seen = {"downloads": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/openapi/v2/media/upload/binary"):
            return httpx.Response(200, json={"code": 0, "data": {"fileName": "openapi/d.bin"}})
        if path.endswith("/task/openapi/create"):
            return httpx.Response(200, json={"code": 0, "data": {"taskId": "77"}})
        if path.endswith("/task/openapi/outputs"):
            return httpx.Response(
                200,
                json={"code": 0, "data": [{"fileUrl": "https://cdn.example.com/out/final.mp4"}]},
            )
        if path.endswith("/final.mp4"):
            seen["downloads"] += 1
            if seen["downloads"] < 3:
                return httpx.Response(400, text="Bad Request")
            return httpx.Response(200, content=MP4_BODY, headers={"content-type": "video/mp4"})
        return httpx.Response(404)

    provider = _provider(tmp_path, handler)
    result = provider.generate_video("", "uploaded", "9:16", "k-7", source=_assets(tmp_path))

    assert seen["downloads"] == 3
    assert result.video_bytes == MP4_BODY


def test_progress_moves_while_task_runs(tmp_path, monkeypatch):
    monkeypatch.setattr("app.providers.digital_human.runninghub.time.sleep", lambda _s: None)
    seen = {"polls": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/openapi/v2/media/upload/binary"):
            return httpx.Response(200, json={"code": 0, "data": {"fileName": "openapi/p.bin"}})
        if path.endswith("/task/openapi/create"):
            return httpx.Response(200, json={"code": 0, "data": {"taskId": "88"}})
        if path.endswith("/task/openapi/outputs"):
            seen["polls"] += 1
            if seen["polls"] < 4:
                return httpx.Response(200, json={"code": 804, "msg": "RUNNING"})
            return httpx.Response(
                200,
                json={"code": 0, "data": [{"fileUrl": "https://cdn.example.com/out/final.mp4"}]},
            )
        return httpx.Response(200, content=MP4_BODY, headers={"content-type": "video/mp4"})

    updates = []
    provider = _provider(tmp_path, handler)
    provider.generate_video(
        "", "uploaded", "9:16", "k-8",
        source=_assets(tmp_path),
        progress=lambda pct, stage: updates.append((pct, stage)),
    )

    percents = [pct for pct, _ in updates]
    assert percents == sorted(percents), percents
    assert percents[-1] >= 80
    assert "lip_sync_and_video_composition" in [stage for _, stage in updates]
