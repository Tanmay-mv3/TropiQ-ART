# ART AI masks

`art_ai_mask.py` creates subject and sky masks for ART's *Local* tools.

## Setup

1. Install Python 3.8+ and the packages:
   `pip install numpy pillow onnxruntime`
   (optional: `pip install rawpy` for better RAW support; without it the
   JPEG preview embedded in the RAW file is used).
2. For *Select subject / background*, put an ONNX model in
   `models/` (see `models/README.md`). *Select sky* works without one.
3. If your Python command is not `python3` (for example `python` or `py` on
   Windows), set it in ART: Preferences -> General -> *AI masks: Python
   command*.

## Using it

In any tool with masks (Local adjustments, Texture, Clarity, ...), press
**Select subject**, **Select sky** or **Select background** in the
"Add a new mask" box. After a few seconds a new mask appears, ready to use.
The mask image is saved next to your photo, in an `ART-masks` folder, so it
travels with the photo and its sidecar file.

Tip: use the mask's *Feather* slider (External mask section) to make the
edges follow the image detail.
