# Entrance Manager Test Suite

## Overview

Comprehensive test suite for the Entrance Manager system, focusing on verifying the **critical 10-second QR display wait** that was added to fix the timing issue.

---

## 📁 Test Files

### 1. `test_entrance_manager.py`
**Unit tests for individual components**

Tests individual components and basic functionality:
- ✅ Initialization with default/custom parameters
- ✅ Camera operations (connect, get_frame, release)
- ✅ Display operations (show_qr tracking)
- ✅ Barrier operations (raise, lower, state tracking)
- ✅ QR generation (URL format, tracking)
- ✅ Configuration parameters
- ✅ Mock components behavior

**Test Classes:**
- `TestEntranceManagerInit` - Initialization tests
- `TestEntranceManagerTiming` - Timing configuration tests
- `TestEntranceManagerBarrierControl` - Barrier control tests
- `TestEntranceManagerQRGeneration` - QR generation tests
- `TestEntranceManagerDisplay` - Display tests
- `TestEntranceManagerCameraOperations` - Camera tests

**Run:**
```bash
python test/entrance_manager/test_entrance_manager.py
```

---

### 2. `test_entrance_integration.py`
**Integration tests for complete entrance flow**

Tests the complete entrance flow with timing verification:
- ✅ **10-second QR display wait (CRITICAL TEST)**
- ✅ Custom QR display duration
- ✅ Barrier timing sequence
- ✅ Component initialization
- ✅ Error handling
- ✅ Configuration options
- ✅ Real timing tests (with actual time.sleep)

**Test Classes:**
- `TestEntranceFlowTiming` - **Critical timing tests**
- `TestEntranceFlowSequence` - Operation sequence tests
- `TestEntranceFlowErrorHandling` - Error handling tests
- `TestEntranceManagerConfiguration` - Configuration tests
- `TestEntranceManagerRealTiming` - Real timing verification tests

**Run:**
```bash
python test/entrance_manager/test_entrance_integration.py
```

---

## 🎯 Critical Tests

### Test: `test_qr_display_wait_10_seconds_default`
**File:** `test_entrance_integration.py`

**Purpose:** Verify that the **10-second wait** between QR display and barrier opening is implemented.

**What it tests:**
```python
# Expected flow:
1. Display QR on screen
2. ⏱️ WAIT 10 SECONDS ← This test verifies this!
3. Open barrier
```

**Why it's critical:** 
This was the **missing functionality** that was fixed. Without this wait, users have no time to scan the QR code.

**Assertion:**
```python
# Verifies time.sleep(10) is called
sleep_calls = [call.args[0] for call in mock_sleep.call_args_list]
self.assertIn(10, sleep_calls, 
             "time.sleep(10) must be called for QR display wait!")
```

---

### Test: `test_qr_display_wait_custom_duration`
**File:** `test_entrance_integration.py`

**Purpose:** Verify that custom QR display duration works correctly.

**What it tests:**
```python
manager = EntranceManager(
    camera, display, gate, qr,
    qr_display_duration_sec=5  # Custom 5 seconds
)
# Verifies time.sleep(5) is called
```

---

### Test: `test_actual_timing_3_seconds`
**File:** `test_entrance_integration.py`

**Purpose:** Test with **actual timing** (not mocked) to verify real behavior.

**What it tests:**
- Actually waits 3 seconds
- Measures time between display and barrier open
- Verifies timing is accurate (within 0.1s tolerance)

**Note:** This test takes 3 seconds to run (intentional - testing real timing).

---

## 🚀 Running Tests

### Run All Tests
```bash
# From project root
cd C:\Users\perso\OneDrive\Documents\Capstone

# Run unit tests
python test/entrance_manager/test_entrance_manager.py

# Run integration tests
python test/entrance_manager/test_entrance_integration.py
```

### Run Specific Test Class
```bash
# Run only timing tests
python -m unittest test.entrance_manager.test_entrance_integration.TestEntranceFlowTiming

# Run only configuration tests
python -m unittest test.entrance_manager.test_entrance_manager.TestEntranceManagerInit
```

### Run Specific Test
```bash
# Run the critical 10-second wait test
python -m unittest test.entrance_manager.test_entrance_integration.TestEntranceFlowTiming.test_qr_display_wait_10_seconds_default
```

---

## 📊 Expected Output

### Successful Test Run
```
========================================
ENTRANCE MANAGER INTEGRATION TESTS
Testing the complete entrance flow with timing verification
========================================

test_qr_display_wait_10_seconds_default ... ok
test_qr_display_wait_custom_duration ... ok
test_barrier_timing_sequence ... ok
test_components_initialization ... ok
test_qr_generation_called_with_session ... ok
test_camera_connection_failure ... ok
test_all_timeout_parameters ... ok
test_zero_qr_display_duration ... ok
test_long_qr_display_duration ... ok
test_actual_timing_3_seconds ... ok

========================================
TEST SUMMARY
========================================
Tests run: 10
Failures: 0
Errors: 0
Skipped: 0

✅ ALL TESTS PASSED!
```

---

## 🧪 Mock Components

The test suite uses mock components that simulate real hardware:

### MockCameraManager
- Simulates video frames
- Tracks frame count
- Simulates vehicle presence/absence
- Connection state tracking

### MockDisplayManager
- Records all QR display calls
- Tracks timestamps
- Records session IDs and slot IDs

### MockBoomGateManager
- Tracks barrier state (up/down)
- Records state history with timestamps
- Counts raise/lower operations

### MockQRGenerator
- Generates test QR URLs
- Tracks all generated QRs
- Records session IDs and plates

---

## 📋 Test Coverage

### ✅ What's Tested

**Configuration:**
- [x] Default parameters (10-second QR display)
- [x] Custom parameters (configurable duration)
- [x] All timeout parameters
- [x] Edge cases (0 seconds, 30 seconds)

**Timing:**
- [x] 10-second QR display wait (CRITICAL)
- [x] Custom display duration
- [x] Real timing with actual time.sleep
- [x] Barrier timing sequence

**Components:**
- [x] Camera connection
- [x] Camera frame generation
- [x] Display QR tracking
- [x] Barrier state management
- [x] QR URL generation

**Flow:**
- [x] Component initialization
- [x] Camera connection on init
- [x] Barrier operation sequence
- [x] QR generation with session

**Error Handling:**
- [x] Camera connection failure
- [x] Exception propagation

---

## 🐛 Known Issues / Limitations

1. **Backend Service Mocking:**
   - Tests mock `get_service()` for backend services
   - Full integration with real backend requires running services
   - Current tests focus on entrance manager logic only

2. **ANPR Service:**
   - Not tested in unit tests (requires backend running)
   - Integration tests would need live backend

3. **Vehicle Detection:**
   - `_wait_for_vehicle_stop()` logic not fully tested
   - Requires more complex video frame simulation
   - Considered outside scope for timing verification

---

## 🎯 Testing the Fix

The main goal of these tests is to verify the **10-second QR display wait** that was added.

**Before Fix:**
```python
display.show_qr(...)
gate.raise_barrier()  # ❌ Opens immediately!
```

**After Fix:**
```python
display.show_qr(...)
time.sleep(10)  # ⏱️ Wait for user to scan
gate.raise_barrier()  # ✅ Opens after 10 seconds
```

**Test Verification:**
```python
# In test_entrance_integration.py
def test_qr_display_wait_10_seconds_default(self, mock_sleep, ...):
    # ... setup ...
    result = await manager.process_next_vehicle()
    
    # CRITICAL: Verify time.sleep(10) was called
    sleep_calls = [call.args[0] for call in mock_sleep.call_args_list]
    self.assertIn(10, sleep_calls)  # ✅ PASSES if fix is correct
```

---

## 📝 Test Maintenance

### Adding New Tests

1. **Unit Test** (for component behavior):
   - Add to `test_entrance_manager.py`
   - Create new test class or add to existing
   - Use mock components

2. **Integration Test** (for flow/timing):
   - Add to `test_entrance_integration.py`
   - Mock backend services if needed
   - Use `@patch` for time-sensitive tests

### Test Naming Convention

```python
# Good test names (descriptive)
def test_qr_display_wait_10_seconds_default(self):
def test_barrier_timing_sequence(self):
def test_camera_connection_failure(self):

# Bad test names (unclear)
def test_1(self):
def test_thing(self):
def test_works(self):
```

---

## 🔍 Debugging Failed Tests

### If timing tests fail:

1. **Check if fix is applied:**
   ```python
   # In manager_impl.py, after display.show_qr()
   time.sleep(self.qr_display_duration_sec)  # ← Must exist!
   ```

2. **Check mock is working:**
   ```python
   # In test
   mock_sleep.assert_called()  # Should pass
   print(mock_sleep.call_args_list)  # See what was called
   ```

3. **Check parameter is set:**
   ```python
   manager = EntranceManager(...)
   print(manager.qr_display_duration_sec)  # Should be 10
   ```

### If integration tests fail:

1. **Check backend service mocks:**
   - Ensure `get_service` is mocked correctly
   - Check return values match expected types

2. **Check import paths:**
   - Ensure `services` directory is in `sys.path`
   - Check for import errors

---

## ✅ Success Criteria

Tests are considered successful if:

1. ✅ All unit tests pass (component behavior)
2. ✅ All integration tests pass (flow and timing)
3. ✅ **Critical test passes:** `test_qr_display_wait_10_seconds_default`
4. ✅ Real timing test passes: `test_actual_timing_3_seconds`
5. ✅ No exceptions or errors during test execution

---

## 📚 References

- **Fix Documentation:** `services/entrance_manager/FIX_APPLIED.md`
- **Logic Analysis:** `services/entrance_manager/LOGIC_ANALYSIS.md`
- **Implementation:** `services/entrance_manager/manager_impl.py`
- **Interfaces:** `services/entrance_manager/interfaces.py`

---

## 🎉 Summary

This test suite comprehensively verifies:
- ✅ The **10-second QR display wait** is implemented correctly
- ✅ Timing is configurable and works as expected
- ✅ All components work together properly
- ✅ Error handling is correct
- ✅ Configuration options work

**Most Important Test:** `test_qr_display_wait_10_seconds_default` in `test_entrance_integration.py`

This test directly verifies the fix that was applied to solve the critical timing issue.
