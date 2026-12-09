from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CredentialsInput(BaseModel):
    # 「账号」：以字符串保存登录标识，兼容邮箱与其他形式的账号名。
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    captcha_id: str | None = None
    captcha_code: str | None = None


class AdminRegistrationInput(CredentialsInput):
    invite_code: str = Field(min_length=4, max_length=64)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: str = "user"
    created_at: datetime


class CaptchaResponse(BaseModel):
    id: str
    image: str
