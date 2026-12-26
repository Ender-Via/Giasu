from pydantic import BaseModel


class TutorAvatarResponse(BaseModel):
    avatarUrl: str | None = None
