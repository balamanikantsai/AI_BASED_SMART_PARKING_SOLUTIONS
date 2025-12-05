from fastapi import FastAPI, HTTPException, Depends, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from typing import List
import logging

from .schemas import (
    EntryRequest, EntryResponse,
    TelegramConnectRequest,
    AllocationRequest, AllocationResponse,
    OccupancyUpdate,
    SlotValidationRequest, SlotValidationResponse,
    SecurityFacesRequest,
    ExitStartRequest, ExitStartResponse,
    ExitVerifyRequest, ExitVerifyResponse,
    PaymentConfirmRequest, GenericResponse, FaceVerifyResponse,
    FaceRegisterResponse, FaceSearchResponse, FaceSearchMatch,
    FaceDetectionsResponse, FaceDetectionModel, FaceBoxModel, FaceCheckResponse,
)
from .container import get_service

from .domain.models import PlateNumber, FaceId
from .services.interfaces import (
    IEntryService, ITelegramService, IAllocationService,
    ISecurityService, IBillingService, IPaymentService, IValidationService
)
from .exceptions import (
    ParkingSystemException, SessionNotFoundException, SlotNotFoundException,
    SlotNotAvailableException, InvalidSessionStateException, PaymentFailedException
)
import sys, os

# Import entrance manager router
services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if services_path not in sys.path:
    sys.path.insert(0, services_path)
try:
    from trash.entrance_manager.api import entrance_router  # type: ignore
except Exception as _e:
    # logger may not be initialized yet here
    print(f"[WARN] Entrance manager router not loaded: {_e}")
    entrance_router = None

# Import exit manager router
try:
    from exit_manager.api import exit_router  # type: ignore
except Exception as _e:
    print(f"[WARN] Exit manager router not loaded: {_e}")
    exit_router = None

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Smart Parking Backend",
    version="2.0.0",
    description="Multi-Agent Smart Parking Framework with SOLID principles - Multi-Part System"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include entrance manager router if available
if entrance_router is not None:
    # Router already declares '/api/v1/entrance' prefix
    app.include_router(entrance_router)

# Include exit manager router if available
if exit_router is not None:
    app.include_router(exit_router)


@app.post("/api/v1/entry/image", response_model=EntryResponse)
async def entry_via_image(
    file: UploadFile = File(...),
):
    """Accept an image file, run ANPR, and create a session via EntryService.

    Note: driver_face_id is not auto-detected here; for demo purposes we set a placeholder.
    Integrate a face recognition pipeline to extract a real FaceId.
    """
    try:
        # Read bytes
        img_bytes = await file.read()

        # Ensure cv_services is importable
        services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if services_path not in sys.path:
            sys.path.insert(0, services_path)

        # Resolve services from container
        entry_service = get_service(IEntryService)

        # ANPR service is optional; try resolve and fallback if missing
        try:
            from cv_services.anpr.interfaces import IANPRService  # type: ignore
            anpr_service = get_service(IANPRService)
            plate_text = anpr_service.recognize_plate(img_bytes).plate_text
        except Exception:
            # Fallback: use the lightweight regex implementation
            from cv_services.anpr.implementation import SimpleRegexANPR  # type: ignore
            fallback_anpr = SimpleRegexANPR()
            plate_text = fallback_anpr.recognize_plate(img_bytes).plate_text

        plate_number = PlateNumber(plate_text)
        # Placeholder driver face id (integrate real face recognition separately)
        driver_face_id = FaceId("driver-face-placeholder")

        session, qr_payload = await entry_service.process_entry(plate_number, driver_face_id)

        return EntryResponse(
            session_id=session.session_id,
            qr_payload=qr_payload,
            message="Scan QR to connect Telegram",
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/face/verify", response_model=FaceVerifyResponse)
async def face_verify(
    image_a: UploadFile = File(...),
    image_b: UploadFile = File(...),
):
    """Compare two face images and return a match score using IFaceService.

    Response example:
    {"is_match": true, "score": 0.92, "distance": 123, "threshold": 400}
    """
    try:
        # Ensure cv_services is importable
        services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if services_path not in sys.path:
            sys.path.insert(0, services_path)

        # Read bytes
        img_a = await image_a.read()
        img_b = await image_b.read()

        # Resolve face service
        try:
            from cv_services.face.interfaces import IFaceService  # type: ignore
        except Exception:
            raise HTTPException(500, "Face service interface not available")

        face_service = get_service(IFaceService)
        # Also return stable face IDs derived from embeddings
        emb_a = face_service.extract_embedding(img_a)
        emb_b = face_service.extract_embedding(img_b)
        result = face_service.compare_embeddings(emb_a, emb_b)
        face_id_a = face_service.face_id(emb_a)
        face_id_b = face_service.face_id(emb_b)
        return FaceVerifyResponse(
            is_match=result.is_match,
            score=result.score,
            distance=result.distance,
            threshold=result.threshold,
            face_id_a=face_id_a,
            face_id_b=face_id_b,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/face/register", response_model=FaceRegisterResponse)
async def face_register(
    subject_id: str = "unknown",
    image: UploadFile = File(...),
):
    try:
        # Ensure cv_services is importable
        services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if services_path not in sys.path:
            sys.path.insert(0, services_path)

        from cv_services.face.interfaces import IFaceService  # type: ignore
        face_service = get_service(IFaceService)
        image_bytes = await image.read()
        face_id = face_service.register_face(image_bytes, subject_id=subject_id)
        return FaceRegisterResponse(face_id=face_id, subject_id=subject_id)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/face/search", response_model=FaceSearchResponse)
async def face_search(
    image: UploadFile = File(...),
    top_k: int = 3,
):
    try:
        services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if services_path not in sys.path:
            sys.path.insert(0, services_path)
        from cv_services.face.interfaces import IFaceService  # type: ignore
        face_service = get_service(IFaceService)
        image_bytes = await image.read()
        matches = face_service.compare_face(image_bytes, top_k=top_k)
        return FaceSearchResponse(
            matches=[FaceSearchMatch(**m) for m in matches]
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/face/detect", response_model=FaceDetectionsResponse)
async def face_detect(
    image: UploadFile = File(...),
):
    try:
        services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if services_path not in sys.path:
            sys.path.insert(0, services_path)
        from cv_services.face.interfaces import IFaceService  # type: ignore
        face_service = get_service(IFaceService)
        image_bytes = await image.read()
        faces = face_service.get_faces(image_bytes)
        return FaceDetectionsResponse(
            faces=[
                FaceDetectionModel(
                    box=FaceBoxModel(
                        x1=f.box.x1, y1=f.box.y1, x2=f.box.x2, y2=f.box.y2, score=f.box.score
                    ),
                    landmarks=f.landmarks,
                ) for f in faces
            ]
        )
    except AttributeError as e:
        # Handle case where face service is not properly configured
        raise HTTPException(500, f"Face service not available: {str(e)}")
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Face detection error: {str(e)}")


@app.post("/api/v1/face/check", response_model=FaceCheckResponse)
async def face_check(
    image: UploadFile = File(...),
    threshold: float = 0.4,
):
    try:
        services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if services_path not in sys.path:
            sys.path.insert(0, services_path)
        from cv_services.face.interfaces import IFaceService  # type: ignore
        face_service = get_service(IFaceService)
        image_bytes = await image.read()
        result = face_service.is_face_registered_in_db(image_bytes, threshold=threshold)
        return FaceCheckResponse(**result)
    except AttributeError as e:
        # Handle case where face service is not properly configured
        raise HTTPException(500, f"Face service not available: {str(e)}")
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Face check error: {str(e)}")


@app.exception_handler(ParkingSystemException)
async def parking_exception_handler(request, exc: ParkingSystemException):
    raise HTTPException(
        status_code=400,
        detail={"error_code": exc.error_code, "message": exc.message}
    )


@app.exception_handler(SessionNotFoundException)
async def session_not_found_handler(request, exc: SessionNotFoundException):
    raise HTTPException(status_code=404, detail=exc.message)


@app.exception_handler(SlotNotFoundException)
async def slot_not_found_handler(request, exc: SlotNotFoundException):
    raise HTTPException(status_code=404, detail=exc.message)


@app.exception_handler(SlotNotAvailableException)
async def slot_not_available_handler(request, exc: SlotNotAvailableException):
    raise HTTPException(status_code=409, detail=exc.message)


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}


@app.post("/api/v1/entry", response_model=EntryResponse)
async def entry(
    req: EntryRequest,
    entry_service: IEntryService = Depends(lambda: get_service(IEntryService))
):
    try:
        plate_number = PlateNumber(req.plate_text)
        driver_face_id = FaceId(req.driver_face_id)
        
        session, qr_payload = await entry_service.process_entry(plate_number, driver_face_id)
        
        return EntryResponse(
            session_id=session.session_id,
            qr_payload=qr_payload,
            message="Scan QR to connect Telegram"
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/telegram/connect", response_model=GenericResponse)
async def telegram_connect(
    req: TelegramConnectRequest,
    telegram_service: ITelegramService = Depends(lambda: get_service(ITelegramService))
):
    success = await telegram_service.link_session(req.session_id, req.telegram_user_id)
    if not success:
        raise SessionNotFoundException(req.session_id)
    
    return GenericResponse(ok=True, message="Telegram linked successfully")


@app.post("/api/v1/allocate", response_model=AllocationResponse)
async def allocate(
    req: AllocationRequest,
    allocation_service: IAllocationService = Depends(lambda: get_service(IAllocationService))
):
    slot = await allocation_service.allocate_slot(
        req.session_id,
        getattr(req, 'requires_accessibility', False),
        getattr(req, 'requires_ev_charging', False)
    )
    
    if not slot:
        raise SlotNotAvailableException()
    
    return AllocationResponse(session_id=req.session_id, slot_id=slot.slot_id)


@app.post("/api/v1/iot/occupancy", response_model=GenericResponse)
async def occupancy(update: OccupancyUpdate):
    # This will be handled by IoT Gateway in production
    # For now, keeping simple implementation
    logger.info(f"Occupancy update: Slot {update.slot_id} = {update.occupied}")
    return GenericResponse(ok=True, message="Occupancy updated")


@app.post("/api/v1/validate/slot", response_model=SlotValidationResponse)
async def validate_slot(
    req: SlotValidationRequest,
    validation_service: IValidationService = Depends(lambda: get_service(IValidationService))
):
    try:
        plate_number = PlateNumber(req.plate_text)
        is_correct, expected_plate = await validation_service.validate_slot_occupancy(
            req.slot_id, plate_number
        )
        
        return SlotValidationResponse(
            slot_id=req.slot_id,
            is_correct=is_correct,
            expected_plate=expected_plate
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/security/faces", response_model=GenericResponse)
async def security_faces(
    req: SecurityFacesRequest,
    security_service: ISecurityService = Depends(lambda: get_service(ISecurityService))
):
    try:
        face_ids = [FaceId(fid) for fid in req.face_ids]
        success = await security_service.register_authorized_faces(req.session_id, face_ids)
        
        if not success:
            raise SessionNotFoundException(req.session_id)
        
        return GenericResponse(ok=True, message="Authorized faces registered")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/exit/start", response_model=ExitStartResponse)
async def exit_start(
    req: ExitStartRequest,
    billing_service: IBillingService = Depends(lambda: get_service(IBillingService))
):
    from .repositories.interfaces import ISessionRepository
    session_repo = get_service(ISessionRepository)
    
    session = await session_repo.get_by_id(req.session_id)
    if not session:
        raise SessionNotFoundException(req.session_id)
    
    billing_amount = await billing_service.calculate_parking_fee(session)
    session.start_exit(billing_amount)
    await session_repo.update(session)
    
    qr_payload, deeplink = await billing_service.generate_payment_link(
        req.session_id, billing_amount
    )
    
    return ExitStartResponse(
        session_id=req.session_id,
        amount_cents=billing_amount.amount_cents,
        currency=billing_amount.currency.value,
        payment_qr_payload=qr_payload,
        payment_deeplink=deeplink
    )


@app.post("/api/v1/exit/verify", response_model=ExitVerifyResponse)
async def exit_verify(
    req: ExitVerifyRequest,
    security_service: ISecurityService = Depends(lambda: get_service(ISecurityService))
):
    try:
        face_id = FaceId(req.driver_face_id)
        is_authorized, requires_approval = await security_service.verify_face_authorization(
            req.session_id, face_id
        )
        
        return ExitVerifyResponse(
            session_id=req.session_id,
            allowed=is_authorized,
            requires_owner_approval=requires_approval,
            reason="Face not recognized" if requires_approval else None
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/v1/payment/confirm", response_model=GenericResponse)
async def payment_confirm(
    req: PaymentConfirmRequest,
    payment_service: IPaymentService = Depends(lambda: get_service(IPaymentService))
):
    success = await payment_service.process_payment(req.session_id, req.status)
    if not success:
        raise PaymentFailedException(req.session_id, "Payment processing failed")
    
    return GenericResponse(ok=True, message="Payment confirmed and gate opened")
