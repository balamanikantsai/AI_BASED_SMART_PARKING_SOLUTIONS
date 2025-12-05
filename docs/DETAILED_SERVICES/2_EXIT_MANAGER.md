# Exit Manager Service - Detailed Documentation

## Overview
The Exit Manager Service handles vehicle exits from the parking facility, including payment verification, vehicle recognition, and exit control.

## Directory Structure
```
services/
└── exit_manager/
    ├── __init__.py
    ├── api.py            # API endpoints
    ├── implementations.py # Service implementations
    ├── interfaces.py     # Abstract interfaces
    ├── manager_impl.py   # Main manager implementation
    ├── managers.py       # Component managers
    ├── run_exit.py      # Service entry point
    └── exits.json       # Configuration file
```

## Components Detail

### 1. Interfaces (`interfaces.py`)
```python
class IExitManager(ABC):
    @abstractmethod
    async def process_exit(self, plate_number: str) -> Dict[str, Any]:
        """Process a vehicle exit request."""
        ...

class IPaymentVerifier(ABC):
    @abstractmethod
    async def verify_payment(self, session_id: str) -> bool:
        """Verify if payment is completed for session."""
        ...

class IExitGateController(ABC):
    @abstractmethod
    def open_gate(self) -> None:
        """Open the exit gate."""
        ...

    @abstractmethod
    def close_gate(self) -> None:
        """Close the exit gate."""
        ...
```

### 2. Manager Implementation (`manager_impl.py`)
```python
class ExitManager:
    def __init__(self,
                 camera: ICameraManager,
                 payment_verifier: IPaymentVerifier,
                 gate: IExitGateController):
        self.camera = camera
        self.payment_verifier = payment_verifier
        self.gate = gate
        self.anpr_service = ANPRService()

    async def process_exit(self, plate_number: str) -> Dict[str, Any]:
        # 1. Verify session exists
        session = await self._get_active_session(plate_number)
        if not session:
            return {"ok": False, "message": "No active session found"}

        # 2. Check payment status
        is_paid = await self.payment_verifier.verify_payment(session.session_id)
        if not is_paid:
            return {"ok": False, "message": "Payment required"}

        # 3. Allow exit
        try:
            self.gate.open_gate()
            await asyncio.sleep(10)  # Wait for vehicle to exit
            self.gate.close_gate()
            
            # 4. Update session status
            await self._complete_session(session.session_id)
            
            return {"ok": True, "message": "Exit successful"}
        except Exception as e:
            return {"ok": False, "message": f"Exit failed: {str(e)}"}
```

### 3. Database Operations

#### Session Status Check
```sql
SELECT session_id, status, payment_status 
FROM sessions 
WHERE vehicle_plate_number = %s 
  AND status != 'completed' 
ORDER BY start_timestamp DESC 
LIMIT 1
```

#### Session Completion
```sql
UPDATE sessions 
SET status = 'completed', 
    end_timestamp = CURRENT_TIMESTAMP 
WHERE session_id = %s
```

### 4. Exit Flow Process

1. **Vehicle Detection**
   - ANPR camera captures plate
   - Plate number verification
   - Session lookup

2. **Payment Verification**
   - Check payment status
   - Verify payment amount
   - Validate payment timestamp

3. **Exit Control**
   - Open gate if paid
   - Monitor vehicle exit
   - Close gate after exit
   - Update session status

### 5. Runner Implementation (`run_exit.py`)
```python
async def process_exit_point(exit_id: str, mgr: ExitManager):
    while True:
        try:
            # 1. Wait for vehicle
            plate = await mgr.detect_vehicle()
            if not plate:
                continue

            # 2. Process exit
            result = await mgr.process_exit(plate)
            
            # 3. Handle result
            if result["ok"]:
                logging.info(f"Exit successful for plate {plate}")
            else:
                logging.warning(f"Exit failed for plate {plate}: {result['message']}")

        except Exception as e:
            logging.error(f"Exit point {exit_id} error: {str(e)}")
            await asyncio.sleep(5)  # Retry delay
```

## Error Handling

### 1. Session Errors
- No active session
- Multiple active sessions
- Invalid session status

### 2. Payment Errors
- Payment verification timeout
- Invalid payment amount
- Payment system unavailable

### 3. Hardware Errors
- Gate malfunction
- Camera failure
- Network issues

### 4. Recovery Procedures
```python
async def handle_gate_error(gate: IExitGateController):
    try:
        # Attempt emergency close
        gate.emergency_close()
    except Exception:
        # Log critical error
        logging.critical("Gate emergency close failed")
        # Notify security
        await notify_security_staff()
```

## Configuration (exits.json)
```json
{
  "exits": [
    {
      "id": "exit-1",
      "camera_url": "rtsp://exit1-camera.local/stream",
      "gate_id": "exit-gate-1",
      "payment_service_url": "http://payment-service/verify"
    }
  ]
}
```

## Testing

### 1. Unit Tests (`test_exit_manager.py`)
```python
async def test_exit_unpaid_session():
    # Arrange
    mock_payment = MockPaymentVerifier(return_value=False)
    mock_gate = MockExitGate()
    manager = ExitManager(mock_camera, mock_payment, mock_gate)

    # Act
    result = await manager.process_exit("ABC123")

    # Assert
    assert not result["ok"]
    assert "Payment required" in result["message"]
    assert not mock_gate.was_opened
```

### 2. Integration Tests
- Full exit flow
- Payment system integration
- Database updates
- Hardware interaction

### 3. Test Scenarios
- Paid session exit
- Unpaid session
- Invalid plate
- Hardware failures
- Network timeouts

## Monitoring and Metrics

### 1. Performance Metrics
- Exit processing time
- Payment verification time
- Gate operation time
- ANPR accuracy

### 2. Error Metrics
- Failed exits
- Payment failures
- Hardware failures
- Recovery attempts

### 3. Logging
```python
logging.info(f"Exit initiated for plate {plate_number}")
logging.warning(f"Payment verification timeout for session {session_id}")
logging.error(f"Gate malfunction at exit {exit_id}")
```

## Security Considerations

1. **Payment Verification**
   - Secure API calls
   - Token validation
   - Timestamp checking

2. **Access Control**
   - Gate override protection
   - Emergency protocols
   - Audit logging

3. **Data Protection**
   - Session data encryption
   - Secure communication
   - Privacy compliance

## Performance Optimizations

1. **Database**
   - Index optimization
   - Connection pooling
   - Query caching

2. **Image Processing**
   - Frame rate optimization
   - ROI processing
   - Cache recent plates

3. **Concurrent Operations**
   - Async I/O
   - Task prioritization
   - Resource pooling