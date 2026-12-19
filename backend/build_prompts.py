"""Optional developer utility. Pass a local Xenova/clip-vit-base-patch32 folder."""

from pathlib import Path
import sys
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from app.agents.vision_labels import LABELS

root = Path(sys.argv[1])
tok = Tokenizer.from_file(str(root / "tokenizer.json"))
tok.enable_padding(pad_id=49407)
prompts = [r[3] for r in LABELS] + [
    "a steel bowl full of raw grated carrots and a grater"
]
ids = np.asarray([i.ids for i in tok.encode_batch(prompts)], dtype=np.int64)
model = ort.InferenceSession(
    str(root / "text_model_quantized.onnx"), providers=["CPUExecutionProvider"]
)
features = model.run(None, {"input_ids": ids})[0]
features /= np.linalg.norm(features, axis=1, keepdims=True)
features[0] = 0.6 * features[-1] + 0.4 * features[0]
features[0] /= np.linalg.norm(features[0])
np.save(Path(__file__).parent / "app/agents/prompts.npy", features[:-1])
