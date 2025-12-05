from typing import List, Optional
from pydantic import BaseModel, Field


class EntryRequest(BaseModel):
    plate_text: str = Field(..., description="Recognized license plate text")
    driver_face_id: str = Field(..., description="Opaque face identifier or hash")


class EntryResponse(BaseModel):
    session_id: str
    qr_payload: str
    message: str


class TelegramConnectRequest(BaseModel):
    session_id: str
    telegram_user_id: str


class AllocationRequest(BaseModel):
    session_id: str


class AllocationResponse(BaseModel):
    session_id: str
    slot_id: str


class OccupancyUpdate(BaseModel):
    slot_id: str
    occupied: bool


class SlotValidationRequest(BaseModel):
    slot_id: str
    plate_text: str


class SlotValidationResponse(BaseModel):
    slot_id: str
    is_correct: bool
    expected_plate: Optional[str] = None


class SecurityFacesRequest(BaseModel):
    session_id: str
    face_ids: List[str]


class ExitStartRequest(BaseModel):
    session_id: str


class ExitStartResponse(BaseModel):
    session_id: str
    amount_cents: int
    currency: str = "INR"
    payment_qr_payload: str
    payment_deeplink: str


class ExitVerifyRequest(BaseModel):
    session_id: str
    driver_face_id: str


class ExitVerifyResponse(BaseModel):
    session_id: str
    allowed: bool
    requires_owner_approval: bool = False
    reason: Optional[str] = None


class PaymentConfirmRequest(BaseModel):
    session_id: str
    status: str  # "success" | "failed"


class GenericResponse(BaseModel):
    ok: bool
    message: Optional[str] = None


class FaceVerifyResponse(BaseModel):
    is_match: bool
    score: float
    distance: int
    threshold: int
    face_id_a: Optional[str] = None
    face_id_b: Optional[str] = None


# Face DB/register/search/detect models
class FaceRegisterResponse(BaseModel):
    ok: bool = True
    face_id: str
    subject_id: Optional[str] = None


class FaceSearchMatch(BaseModel):
    face_id: str
    subject_id: Optional[str] = None
    score: float
    distance: float


class FaceSearchResponse(BaseModel):
    matches: List[FaceSearchMatch]


class FaceBoxModel(BaseModel):
    x1: int
    y1: int
    x2: int
    y2: int
    score: float


class FaceDetectionModel(BaseModel):
    box: FaceBoxModel
    landmarks: Optional[dict] = None


class FaceDetectionsResponse(BaseModel):
    faces: List[FaceDetectionModel]


class FaceCheckResponse(BaseModel):
    matched: bool
    subject_id: Optional[str] = None
    distance: Optional[float] = None
    score: Optional[float] = None
    message: Optional[str] = None

