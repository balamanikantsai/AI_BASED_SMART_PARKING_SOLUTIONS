# Quick Start Guide - Face Recognition Tests

## 🚀 Quick Setup (3 Steps)

### Step 1: Install Dependencies
```bash
pip install deepface retinaface opencv-python Pillow
```

### Step 2: Add Test Image
Place an image named `image.png` with **3 faces** in:
```
test/testdata/cv_services/face/image.png
```

### Step 3: Run Tests
```bash
python test\cv_services\face\test_face_implementation.py
```

---

## 📋 What Gets Tested

✅ **`_bbox_intersects`** - Bounding box intersection logic  
✅ **`_get_next_face_number`** - Sequential face numbering  
✅ **`extract_all_faces`** - Extract 3 faces from image  
✅ **`store_faces_in_region`** - Store faces with session_id=-10000  
✅ **`_store_face_in_db`** - Database insertion  

---

## 📊 Expected Results

```
Tests run: 7
Successes: 7
Failures: 0
Errors: 0
```

✓ Detects **exactly 3 faces** from `image.png`  
✓ Stores **3 face images** as `face_1.jpg`, `face_2.jpg`, `face_3.jpg`  
✓ Creates database entries with **session_id = "-10000"**  

---

## 🖼️ Test Image Requirements

- **Format**: PNG or JPEG
- **Faces**: Exactly 3 people
- **Quality**: Clear, front-facing faces
- **Lighting**: Good lighting, no blur

### Where to Get Test Images:
- [Unsplash](https://unsplash.com/s/photos/three-people)
- [Pexels](https://pexels.com/search/three-people/)
- Your own photos with 3 people

---

## 🐛 Common Issues

### ❌ "DeepFace not available"
**Fix**: `pip install deepface retinaface`

### ❌ "Test image not found"
**Fix**: Add `image.png` to `test/testdata/cv_services/face/`

### ❌ "Expected 3 faces, but detected X"
**Fix**: Replace image with one that has exactly 3 clear faces

### ⚠️ "Database operation failed"
**Status**: ✅ OK (expected in test environment)

---

## 📁 Test Files Created

```
test/
├── cv_services/
│   └── face/
│       ├── test_face_implementation.py  ← Main test suite
│       └── README.md                    ← Detailed documentation
└── testdata/
    └── cv_services/
        └── face/
            ├── image.png                ← YOU ADD THIS
            └── generate_test_image.py   ← Placeholder generator
```

---

## 🎯 Test Parameters

| Parameter | Value |
|-----------|-------|
| Session ID | `-10000` |
| Expected Faces | `3` |
| Storage Path | `people_faces/face_N.jpg` |
| Database Table | `people_info` |

---

## 💡 Pro Tips

1. **Use Real Photos**: Don't use generated/drawn faces - they won't be detected
2. **Face Quality**: Clear, well-lit, front-facing faces work best
3. **Image Size**: 800x600 or larger recommended
4. **File Format**: PNG preferred, JPEG also works
5. **Test Isolation**: Tests use temp directories, safe to run repeatedly

---

## 📞 Need Help?

Check the detailed README:
```
test/cv_services/face/README.md
```

Or run with verbose output:
```bash
python test\cv_services\face\test_face_implementation.py -v
```
