#!/usr/bin/env python3
"""
art_ai_mask.py -- generates "smart" masks (subject, sky) for ART.

ART calls this script when you press one of the AI buttons in a mask panel.
The result is a grayscale PNG that ART loads as an *external mask*, so it
benefits from all the usual mask tools (feather, invert, curve, refine...).

Usage (normally done by ART itself):

    python3 art_ai_mask.py --task subject --input photo.jpg \
        --output photo-subject.png --log job.log \
        --models /usr/share/ART/ai/models --models ~/.config/ART/ai-models

Tasks
    subject   salient-object / person segmentation with an ONNX model
              (needs a model file, see models/README.md)
    sky       sky segmentation. Uses an ONNX sky model when one is installed,
              otherwise a built-in classical method (colour + smoothness +
              connectivity to the top of the frame), which works for typical
              landscape skies but is less robust than a neural network.

Requirements: Python 3.8+, numpy and Pillow; onnxruntime for the neural
network models (pip install numpy pillow onnxruntime).
RAW files: uses rawpy if installed, otherwise the largest JPEG preview that
is embedded in the file.

The first line of the --log file is "OK <details>" or "ERROR <message>".
"""

import argparse
import json
import os
import sys
import traceback
import warnings

warnings.filterwarnings("ignore")  # e.g. Pillow's "Corrupt EXIF data"


class UserError(Exception):
    """An error whose message can be shown to the user as it is."""


RAW_EXTENSIONS = {
    ".3fr", ".arw", ".cr2", ".cr3", ".crw", ".dcr", ".dng", ".erf", ".fff",
    ".gpr", ".iiq", ".kdc", ".mef", ".mos", ".mrw", ".nef", ".nrw", ".orf",
    ".pef", ".raf", ".raw", ".rw2", ".rwl", ".sr2", ".srf", ".srw", ".x3f",
}

DEFAULT_MODEL_CFG = {
    "size": 320,
    "mean": [0.485, 0.456, 0.406],
    "std": [0.229, 0.224, 0.225],
    "norm": "max",      # "max": divide by the max pixel value; "255": by 255
    "minmax": True,     # rescale the network output to [0, 1]
    "sigmoid": False,   # apply a sigmoid to the network output
    "output": 0,        # which network output to use
    "channel": 0,       # which channel of that output
}


def write_log(path, text):
    if not path:
        return
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.rstrip("\n") + "\n")
    except OSError:
        pass


# --------------------------------------------------------------------------
# image loading
# --------------------------------------------------------------------------

def _require_imaging():
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError as e:
        raise UserError(
            "Missing Python package (%s). Install with: "
            "pip install numpy pillow onnxruntime" % e.name)


def _embedded_jpegs(path, limit=64 * 1024 * 1024):
    """Yield the candidate JPEG streams found inside a (raw) file, biggest
    first."""
    with open(path, "rb") as f:
        data = f.read(limit)
    found = []
    pos = 0
    while True:
        s = data.find(b"\xff\xd8\xff", pos)
        if s < 0:
            break
        e = data.find(b"\xff\xd9", s + 2)
        # keep scanning for the real end marker of this stream: take the
        # last EOI before the next SOI
        nxt = data.find(b"\xff\xd8\xff", s + 3)
        end = e
        while e >= 0 and (nxt < 0 or e < nxt):
            end = e
            e = data.find(b"\xff\xd9", e + 2)
        if end > s:
            found.append((end - s, s, end + 2))
        pos = s + 3
    found.sort(reverse=True)
    for _, s, e in found:
        yield data[s:e]


def _exif_orientation(path):
    import warnings
    from PIL import Image
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with Image.open(path) as im:
                return int(im.getexif().get(274, 1) or 1)
    except Exception:
        return 1


def _apply_orientation(im, orientation):
    from PIL import Image
    ops = {
        2: [Image.FLIP_LEFT_RIGHT],
        3: [Image.ROTATE_180],
        4: [Image.FLIP_TOP_BOTTOM],
        5: [Image.TRANSPOSE],
        6: [Image.ROTATE_270],
        7: [Image.TRANSVERSE],
        8: [Image.ROTATE_90],
    }
    for op in ops.get(orientation, []):
        im = im.transpose(op)
    return im


def load_image(path, max_side):
    """Returns an upright RGB PIL image with its long side <= max_side."""
    _require_imaging()
    import io
    from PIL import Image, ImageOps

    ext = os.path.splitext(path)[1].lower()
    im = None
    if ext in RAW_EXTENSIONS:
        try:
            import rawpy  # optional
            with rawpy.imread(path) as raw:
                rgb = raw.postprocess(half_size=True, use_camera_wb=True,
                                      output_bps=8)
            im = Image.fromarray(rgb)  # rawpy already applies the rotation
        except ImportError:
            pass
        except Exception:
            im = None
        if im is None:
            orient = _exif_orientation(path)
            best = None
            for blob in _embedded_jpegs(path):
                try:
                    cand = Image.open(io.BytesIO(blob))
                    cand.load()
                except Exception:
                    continue
                if best is None or cand.width * cand.height > \
                        best.width * best.height:
                    best = cand
                if best.width >= 1000:
                    break
            if best is None:
                raise UserError(
                    "Cannot read this RAW file. Install rawpy "
                    "(pip install rawpy) or enable an embedded JPEG preview "
                    "in the camera.")
            had_orientation = int(best.getexif().get(274, 1) or 1) != 1
            best = ImageOps.exif_transpose(best)
            im = best if had_orientation else _apply_orientation(best, orient)
    else:
        try:
            im = Image.open(path)
            if im.format == "JPEG":
                im.draft("RGB", (max_side * 2, max_side * 2))
            im = ImageOps.exif_transpose(im)
        except Exception as e:
            raise UserError("Cannot read the image: %s" % e)

    im = im.convert("RGB")
    w, h = im.size
    s = max(w, h)
    if s > max_side:
        k = max_side / float(s)
        im = im.resize((max(1, round(w * k)), max(1, round(h * k))),
                       Image.LANCZOS)
    return im


# --------------------------------------------------------------------------
# neural network masks (ONNX)
# --------------------------------------------------------------------------

def _model_dirs(dirs):
    env = os.environ.get("ART_AI_MODELS")
    out = []
    if env:
        out.extend(p for p in env.split(os.pathsep) if p)
    out.extend(dirs or [])
    # user directories are listed last by ART: they take precedence
    return [d for d in reversed(out) if os.path.isdir(d)]


def _model_candidates(task, dirs):
    """(cfg, path) pairs for the task, best first. Directories listed first
    take precedence; each may bring its own models.json."""
    for d in dirs:
        cfgs = []
        jp = os.path.join(d, "models.json")
        if os.path.isfile(jp):
            try:
                with open(jp, "r", encoding="utf-8") as f:
                    cfgs = json.load(f).get(task, [])
            except (OSError, ValueError) as e:
                raise UserError("Invalid %s: %s" % (jp, e))
        for c in cfgs:
            p = os.path.join(d, c.get("file", ""))
            if os.path.isfile(p):
                cfg = dict(DEFAULT_MODEL_CFG)
                cfg.update(c)
                yield cfg, p


def run_model(img, cfg, model_path):
    import numpy as np
    from PIL import Image
    try:
        import onnxruntime as ort
    except ImportError:
        raise UserError("onnxruntime is not installed. "
                        "Install with: pip install onnxruntime")

    avail = ort.get_available_providers()
    providers = [p for p in ("CUDAExecutionProvider", "CoreMLExecutionProvider",
                             "DmlExecutionProvider") if p in avail]
    providers.append("CPUExecutionProvider")
    try:
        sess = ort.InferenceSession(model_path, providers=providers)
    except Exception:
        sess = ort.InferenceSession(model_path,
                                    providers=["CPUExecutionProvider"])

    inp = sess.get_inputs()[0]
    sw = sh = int(cfg["size"])
    shp = inp.shape
    if len(shp) == 4 and isinstance(shp[2], int) and isinstance(shp[3], int):
        sh, sw = shp[2], shp[3]

    small = img.resize((sw, sh), Image.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)
    if cfg["norm"] == "max":
        arr = arr / max(float(arr.max()), 1e-6)
    else:
        arr = arr / 255.0
    mean = np.asarray(cfg["mean"], dtype=np.float32)
    std = np.asarray(cfg["std"], dtype=np.float32)
    arr = (arr - mean) / std
    x = np.ascontiguousarray(arr.transpose(2, 0, 1)[None], dtype=np.float32)

    outs = sess.run(None, {inp.name: x})
    out = np.asarray(outs[min(int(cfg["output"]), len(outs) - 1)])
    out = np.squeeze(out)
    if out.ndim == 3:
        out = out[min(int(cfg["channel"]), out.shape[0] - 1)]
    if out.ndim != 2:
        raise UserError("Unexpected model output shape %s" % (out.shape,))
    out = out.astype(np.float32)
    if cfg["sigmoid"]:
        out = 1.0 / (1.0 + np.exp(-np.clip(out, -30, 30)))
    if cfg["minmax"]:
        lo, hi = float(out.min()), float(out.max())
        out = (out - lo) / max(hi - lo, 1e-6)
    return np.clip(out, 0.0, 1.0)


# --------------------------------------------------------------------------
# classical sky detection (no model needed)
# --------------------------------------------------------------------------

def _box_mean(a, r):
    """Box filter of radius r using an integral image."""
    import numpy as np
    k = 2 * r + 1
    p = np.pad(a, r, mode="edge")
    c = p.cumsum(0).cumsum(1)
    c = np.pad(c, ((1, 0), (1, 0)))
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s / float(k * k)


def _dilate(m):
    import numpy as np
    p = np.pad(m, 1)
    out = m.copy()
    h, w = m.shape
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            out |= p[dy:dy + h, dx:dx + w]
    return out


def _erode(m):
    import numpy as np
    return ~_dilate(~m)


def sky_heuristic(img):
    """Returns a float mask in [0,1] at a reduced resolution, or None when no
    sky was found."""
    import numpy as np
    from PIL import Image, ImageFilter

    w, h = img.size
    k = 512.0 / max(w, h)
    sw, sh = max(8, round(w * k)), max(8, round(h * k))
    small = img.resize((sw, sh), Image.BILINEAR)
    a = np.asarray(small, dtype=np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(2)
    mn = a.min(2)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b

    # local texture: standard deviation of the luminance
    rad = 2
    m1 = _box_mean(lum, rad)
    m2 = _box_mean(lum * lum, rad)
    tex = np.sqrt(np.maximum(m2 - m1 * m1, 0.0))
    smooth = tex < 0.03

    blue = (b >= g * 0.97) & (b > r + 0.04) & (lum > 0.22)
    # overcast / hazy / very pale sky: bright and nearly colourless
    pale = (sat < 0.14) & (lum > 0.62)
    # warm sunrise/sunset glow near the top of the frame is allowed when
    # smooth and bright
    warm = (r > b) & (sat > 0.15) & (lum > 0.45) & smooth

    cand = (blue | pale | warm) & smooth
    # drop isolated pixels
    cand = _dilate(_erode(cand))

    # seeds: candidate pixels in the upper part of the frame
    top = max(2, int(sh * 0.12))
    seeds = np.zeros_like(cand)
    seeds[:top] = cand[:top]
    if not seeds.any():
        return None

    sky = seeds
    for _ in range(max(sw, sh) * 2):
        nxt = _dilate(sky) & cand
        if (nxt == sky).all():
            break
        sky = nxt

    area = float(sky.mean())
    if area < 0.01:
        return None

    # close small holes (birds, thin branches, sun)
    closed = sky
    for _ in range(3):
        closed = _dilate(closed)
    for _ in range(3):
        closed = _erode(closed)
    sky = closed | sky

    mask = Image.fromarray((sky * 255).astype(np.uint8), "L")
    mask = mask.filter(ImageFilter.GaussianBlur(radius=max(1.0, sw / 300.0)))
    return np.asarray(mask, dtype=np.float32) / 255.0


# --------------------------------------------------------------------------

def run(args):
    _require_imaging()
    import numpy as np
    from PIL import Image

    if not os.path.isfile(args.input):
        raise UserError("Image not found: %s" % args.input)

    img = load_image(args.input, args.max_size)
    dirs = _model_dirs(args.models)

    mask = None
    detail = ""
    for cfg, path in _model_candidates(args.task, dirs):
        mask = run_model(img, cfg, path)
        detail = os.path.basename(path)
        break

    if mask is None:
        if args.task == "sky":
            mask = sky_heuristic(img)
            if mask is None:
                raise UserError("No sky found in this image.")
            detail = "built-in sky detection"
        else:
            raise UserError(
                "No AI model installed for '%s'. Put a model file (for "
                "example u2net.onnx) into the ai/models folder, see "
                "models/README.md." % args.task)

    mw, mh = mask.shape[1], mask.shape[0]
    if (mw, mh) != img.size:
        m = Image.fromarray(mask.astype(np.float32), "F")
        m = m.resize(img.size, Image.BICUBIC)
        mask = np.clip(np.asarray(m, dtype=np.float32), 0.0, 1.0)

    g = (mask * 255.0 + 0.5).astype(np.uint8)
    out = Image.fromarray(np.stack([g, g, g], axis=2), "RGB")
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    tmp = args.output + ".tmp"
    out.save(tmp, format="PNG")
    os.replace(tmp, args.output)
    return "OK %s" % detail


def main(argv=None):
    ap = argparse.ArgumentParser(description="ART AI mask helper")
    ap.add_argument("--task", choices=("subject", "sky"), required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--log", default="")
    ap.add_argument("--models", action="append", default=[],
                    help="model directory (can be given several times; "
                         "later ones take precedence)")
    ap.add_argument("--max-size", type=int, default=2048)
    args = ap.parse_args(argv)

    try:
        msg = run(args)
        write_log(args.log, msg)
        return 0
    except UserError as e:
        write_log(args.log, "ERROR %s" % e)
        return 1
    except Exception as e:  # pragma: no cover
        write_log(args.log, "ERROR Unexpected failure: %s\n%s" %
                  (e, traceback.format_exc()))
        return 2


if __name__ == "__main__":
    sys.exit(main())
