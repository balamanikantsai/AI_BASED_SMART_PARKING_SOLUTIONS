# Quick Test Guide - Entrance Manager

## 🚀 Quick Start

### Run All Tests
```bash
cd C:\Users\perso\OneDrive\Documents\Capstone
python test/entrance_manager/run_tests.py
```

This runs:
1. ✅ Unit tests (components)
2. ✅ Integration tests (flow + timing)

---

## 📋 Individual Test Files

### 1. Unit Tests Only
```bash
python test/entrance_manager/test_entrance_manager.py
```

**Tests:**
- Component initialization
- Camera operations
- Display operations
- Barrier control
- QR generation
- Configuration parameters

**Duration:** ~1 second

---

### 2. Integration Tests Only
```bash
python test/entrance_manager/test_entrance_integration.py
```

**Tests:**
- ⏱️ **10-second QR display wait** (CRITICAL)
- Custom display duration
- Complete entrance flow
- Real timing verification
- Error handling

**Duration:** ~5 seconds (includes real timing test)

---

## 🎯 Critical Tests

### Test the 10-Second Wait Fix
```bash
python -m unittest test.entrance_manager.test_entrance_integration.TestEntranceFlowTiming.test_qr_display_wait_10_seconds_default
```

This is the **most important test** - verifies the fix is applied correctly.

---

## 📊 Expected Output

### ✅ Success
```
================================================================================
                        ENTRANCE MANAGER TEST SUITE                            
================================================================================

TEST SET 1: Unit Tests
----------------------
test_init_default_parameters ... ok
test_init_custom_parameters ... ok
test_init_connects_camera ... ok
test_qr_display_duration_default ... ok
test_qr_display_duration_configurable ... ok
test_barrier_starts_down ... ok
test_barrier_raise_lowers_correctly ... ok
test_barrier_state_history_tracking ... ok
test_qr_generate_format ... ok
test_qr_generate_tracking ... ok
test_display_show_qr_records_call ... ok
test_display_multiple_qr_calls ... ok
test_camera_connection ... ok
test_camera_frame_generation ... ok
test_camera_frame_sequence ... ok
test_camera_release ... ok

Ran 16 tests in 0.050s
OK

TEST SET 2: Integration Tests
-----------------------------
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

Ran 10 tests in 3.150s
OK

================================================================================
                              TEST SUMMARY                                     
================================================================================

Unit Tests:
  Tests run: 16
  ✅ Failures: 0
  ✅ Errors: 0
  Skipped: 0

Integration Tests:
  Tests run: 10
  ✅ Failures: 0
  ✅ Errors: 0
  Skipped: 0

Overall:
  Total tests: 26
  ✅ Total failures: 0
  ✅ Total errors: 0
  Total skipped: 0

✅ ALL TESTS PASSED! 🎉

The entrance manager implementation is correct!
✓ 10-second QR display wait is implemented
✓ All components working correctly
✓ Timing is accurate
```

---

## 🐛 Troubleshooting

### Import Errors
```
ModuleNotFoundError: No module named 'entrance_manager'
```

**Fix:**
```bash
# Make sure you're in the project root
cd C:\Users\perso\OneDrive\Documents\Capstone

# Run from project root
python test/entrance_manager/run_tests.py
```

---

### Test Failures
```
FAIL: test_qr_display_wait_10_seconds_default
AssertionError: 10 not found in sleep_calls
```

**Meaning:** The 10-second wait is NOT implemented!

**Fix:** Check `services/entrance_manager/manager_impl.py` line ~246:
```python
# Should have this code:
display.show_qr(qr_url, session.session_id, slot.slot_id if slot else None)
time.sleep(self.qr_display_duration_sec)  # ← Must exist!
gate.raise_barrier()
```

---

### OpenCV/NumPy Errors
```
ImportError: numpy not found
```

**Fix:**
```bash
# Activate virtual environment first
.venv\Scripts\activate

# Install dependencies
pip install numpy opencv-python
```

---

## 📝 Test Coverage

| Component | Unit Tests | Integration Tests |
|-----------|-----------|-------------------|
| Initialization | ✅ | ✅ |
| Camera | ✅ | ✅ |
| Display | ✅ | ✅ |
| Barrier | ✅ | ✅ |
| QR Generator | ✅ | ✅ |
| **10s Wait** | ✅ | ✅ **CRITICAL** |
| Custom Duration | ✅ | ✅ |
| Real Timing | ❌ | ✅ |
| Error Handling | ❌ | ✅ |

---

## 🎯 What Each Test Verifies

### Unit Tests (`test_entrance_manager.py`)
1. ✅ Manager initializes with correct default values
2. ✅ `qr_display_duration_sec` defaults to 10 seconds
3. ✅ All parameters are configurable
4. ✅ Camera connects on initialization
5. ✅ Barrier state tracking works
6. ✅ Display records QR calls
7. ✅ QR generation creates correct URLs

### Integration Tests (`test_entrance_integration.py`)
1. ✅ **`time.sleep(10)` is called** ← MOST IMPORTANT
2. ✅ Custom durations work (e.g., 5 seconds)
3. ✅ Actual timing is accurate (within 0.1s)
4. ✅ Components work together
5. ✅ Errors are handled properly
6. ✅ Configuration options work in full flow

---

## ⏱️ Test Duration

- **Unit Tests:** < 1 second
- **Integration Tests:** ~5 seconds (includes 3-second real timing test)
- **Total:** ~6 seconds

---

## 🔍 Verify the Fix Manually

If you want to verify the fix without running tests:

1. **Check the code:**
```bash
# Open manager_impl.py
code services/entrance_manager/manager_impl.py

# Look for lines ~244-248:
# 4) Generate QR deep link and display it
qr_url = self.qr.generate(session.session_id, plate)
display.show_qr(qr_url, session.session_id, slot.slot_id if slot else None)

# 4.5) Wait for configured duration for user to scan QR code
print(f"[EntranceManager] Displaying QR for {self.qr_display_duration_sec} seconds...")
time.sleep(self.qr_display_duration_sec)  # ← THIS LINE MUST EXIST!
print("[EntranceManager] QR display time completed. Opening barrier...")

# 5) Open boom gate
gate.raise_barrier()
```

2. **Check the parameter:**
```bash
# Look for __init__ method (~line 24):
def __init__(self,
             camera: ICameraManager,
             display: IDisplayManager,
             gate: IBoomGateManager,
             qr: IQRGenerator,
             *,
             stop_timeout_sec: int = 30,
             clear_timeout_sec: int = 20,
             clear_required_frames: int = 10,
             qr_display_duration_sec: int = 10):  # ← THIS MUST EXIST!
    # ...
    self.qr_display_duration_sec = qr_display_duration_sec  # ← THIS MUST EXIST!
```

If both exist, the fix is applied correctly! ✅

---

## 📚 Documentation

- **Full Test Documentation:** `test/entrance_manager/README.md`
- **Fix Details:** `services/entrance_manager/FIX_APPLIED.md`
- **Logic Analysis:** `services/entrance_manager/LOGIC_ANALYSIS.md`

---

## ✅ Success Checklist

After running tests, verify:
- [x] All 16 unit tests pass
- [x] All 10 integration tests pass
- [x] **Critical test passes:** `test_qr_display_wait_10_seconds_default`
- [x] Real timing test passes: `test_actual_timing_3_seconds`
- [x] No import errors
- [x] No exceptions during execution

If all checked ✅ → **Fix is working correctly!** 🎉
