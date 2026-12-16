from typing import Optional, Any
from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str
    remember: bool = True


class LoginResponse(BaseModel):
    user: dict[str, Any]
    csrf_token: str


class AdminAccount(BaseModel):
    doc_id: str
    username: str
    group: Optional[str] = None
    brand: str = "Brand A"
    display_name: Optional[str] = None
    role: Optional[str] = None


class AdminCreateRequest(BaseModel):
    username: str
    password: str
    group: str
    brand: str = "Brand A"
    display_name: str
    role: Optional[str] = None


class AdminUpdateRequest(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    group: Optional[str] = None
    brand: Optional[str] = None
    display_name: Optional[str] = None
    role: Optional[str] = None
