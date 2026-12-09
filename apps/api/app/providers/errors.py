class ProviderError(Exception):
    def __init__(self, provider: str, message: str, *, retryable: bool = True) -> None:
        self.provider = provider
        self.retryable = retryable
        super().__init__(message)


class ProviderNotConfigured(ProviderError):
    def __init__(self, provider: str, capability: str) -> None:
        super().__init__(
            provider,
            f"{capability} is not configured for provider {provider}.",
            retryable=False,
        )
