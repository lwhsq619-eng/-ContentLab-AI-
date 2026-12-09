from concurrent.futures import ThreadPoolExecutor, TimeoutError
from functools import partial

from app.providers.errors import ProviderError


def call_provider(provider, method, *args, **kwargs):
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ai-provider")
    future = executor.submit(partial(method, *args, **kwargs))
    try:
        return future.result(timeout=provider.timeout_seconds)
    except TimeoutError as exc:
        future.cancel()
        raise ProviderError(provider.name, "Provider call timed out.") from exc
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(provider.name, "Provider request failed.") from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
