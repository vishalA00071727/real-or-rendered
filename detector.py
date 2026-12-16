"""Everything that touches the model. There is no Flask code in this file."""
import io
import json
import os
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

MODEL_DIR = Path(__file__).parent / "model"
FORMATS = ("JPEG", "PNG", "WEBP")
SMALLEST_SIDE = 32
MOST_PIXELS = 24_000_000


class BadImage(ValueError):
    """The upload cannot be checked. The text is shown to the user."""


def open_picture(data):
    """Turn uploaded bytes into an upright RGB picture, or raise BadImage."""
    if not data:
        raise BadImage("That file is empty. Choose another picture.")
    try:
        picture = Image.open(io.BytesIO(data), formats=FORMATS)
        picture.draft("RGB", (1024, 1024))  # large JPEGs are decoded smaller, which saves memory
        if picture.width * picture.height > MOST_PIXELS:
            raise BadImage("That picture has too many pixels. Use one under 24 megapixels.")
        picture.load()
        picture = ImageOps.exif_transpose(picture)
    except BadImage:
        raise
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise BadImage("That file is not a picture the app can read. Use a JPG, PNG or WebP file.") from None
    if min(picture.size) < SMALLEST_SIDE:
        raise BadImage(
            f"That picture is {picture.width} x {picture.height} pixels. Each side needs at least {SMALLEST_SIDE}."
        )
    if picture.mode in ("RGBA", "LA", "PA") or "transparency" in picture.info:
        picture = picture.convert("RGBA")
        white = Image.new("RGBA", picture.size, "white")
        picture = Image.alpha_composite(white, picture)
    return picture.convert("RGB")


class Detector:
    def __init__(self, folder=MODEL_DIR):
        folder = Path(folder)
        if not (folder / "convnext_cifake.onnx").is_file():
            raise SystemExit("There is no model yet. Run Milestone_03_A00071727.ipynb first, it writes the model folder.")
        self.config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self.labels = json.loads((folder / "labels.json").read_text(encoding="utf-8"))
        self.mean = np.array(self.config["mean"], dtype=np.float32)
        self.std = np.array(self.config["std"], dtype=np.float32)
        options = ort.SessionOptions()
        options.intra_op_num_threads = int(os.environ.get("MODEL_THREADS", 0))  # 0 means use all cores
        options.enable_cpu_mem_arena = False  # uses less memory on a small server
        self.session = ort.InferenceSession(
            str(folder / "convnext_cifake.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def shrink(self, picture):
        """Cut out the middle square and shrink it to 32 x 32, like the training pictures.

        A CIFAKE picture is already 32 x 32, so this step does not change it.
        """
        side = self.config["trained_on_size"]
        if picture.size == (side, side):
            return picture
        return ImageOps.fit(picture, (side, side), Image.Resampling.BILINEAR)

    def to_input(self, picture):
        """The evaluation steps from the notebook: enlarge, scale to 0-1, normalise."""
        size = self.config["input_size"]
        pixels = np.asarray(picture.resize((size, size), Image.Resampling.BICUBIC), dtype=np.float32) / 255
        return ((pixels - self.mean) / self.std).transpose(2, 0, 1)[None]

    def check(self, picture, shrink=True):
        """Return the verdict, the confidence, both probabilities and the 32 x 32 picture."""
        small = self.shrink(picture) if shrink else picture
        values = self.to_input(small)
        start = time.perf_counter()
        scores = self.session.run(None, {"image": values})[0][0].astype(np.float64)
        model_ms = (time.perf_counter() - start) * 1000
        exp = np.exp(scores - scores.max())
        probabilities = exp / exp.sum()
        best = int(probabilities.argmax())
        confidence = float(probabilities[best])
        return {
            "label": self.labels[best],
            "verdict": self.labels[best] if confidence >= self.config["confidence_limit"] else "UNSURE",
            "confidence": confidence,
            "probabilities": dict(zip(self.labels, probabilities.tolist())),
            "model_ms": model_ms,
            "small": small,
        }
