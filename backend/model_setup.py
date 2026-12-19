"""Download model weights to an application-local directory. No videos leave the computer."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import shutil
import time
import urllib.request

ROOT = Path(__file__).resolve().parent / "models"
WHISPER = "Systran/faster-whisper-tiny/resolve/main/"
CLIP = "Xenova/clip-vit-base-patch32/resolve/main/onnx/"
FILES = {
    "whisper/config.json": (
        WHISPER + "config.json",
        "a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8",
    ),
    "whisper/model.bin": (
        WHISPER + "model.bin",
        "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1",
    ),
    "whisper/tokenizer.json": (
        WHISPER + "tokenizer.json",
        "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    ),
    "whisper/vocabulary.txt": (
        WHISPER + "vocabulary.txt",
        "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
    ),
    "vision.onnx": (
        CLIP + "vision_model_quantized.onnx",
        "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    ),
}


def valid(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


def install(key):
    dest = ROOT / key
    url, digest = FILES[key]
    if valid(dest, digest):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    print("Downloading", key, flush=True)
    for attempt in range(3):
        try:
            with (
                urllib.request.urlopen(
                    "https://huggingface.co/" + url, timeout=100
                ) as src,
                tmp.open("wb") as out,
            ):
                shutil.copyfileobj(src, out)
            if not valid(tmp, digest):
                raise ValueError("Model download integrity check failed for " + key)
            tmp.replace(dest)
            return
        except Exception:
            tmp.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2**attempt)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(install, FILES))
    print("Local Whisper and CLIP models verified.")
