# How the video studio works

React on /studio sends a multipart upload to FastAPI. The API stores a UUID-keyed file, creates a ProcessingJob in SQLite and runs the processing task in the local server. The frontend polls stage status. FFmpeg extracts mono PCM audio. Browser WebM and MOV clips are normalized to MP4.

The [Strands graph](../backend/app/agents/winter.py) uses five deterministic AgentBase implementations. The SDK manages execution order, a join and node results. The nodes pass typed recipe evidence via job-local state. This is a workflow with ML models and Python rules. It does not call a cloud language model in local video mode.

| Node | Inputs and operation | Output |
| --- | --- | --- |
| Speech | Whisper tiny on CPU, Amazon Transcribe in live mode, or the exact sample’s captions when weights are missing | Speech intervals bounded by recording length |
| Frames | Prioritize measurement words, then other utterances and nearby frames. The default budget is 18. | Timed JPEGs, quality warnings and candidate visual actions |
| Ingredients | Speech glossary and measurement patterns | Ingredient list with explicit amounts only when supported |
| Alignment | Join the two branches. Prioritize visibility, a relevant gesture and proximity to the cue or midpoint. Only use frames inside the spoken interval. | Linked moments, or speech-only steps if no frame fits |
| Review | Validate a Pydantic recipe and flag missing amounts | Editable draft, source labels and SDK execution counts |

The graph branches from Speech to Frames and Ingredients. Alignment depends on both, then Review runs. No parallel speed-up is assumed. When speech is absent, representative frames become manual review prompts. No nearest frame from another interval is attached as evidence. Sampling instants are approximate to video frame resolution.

The [timing helper](../backend/app/utils/cooking_cues.py) retains a single measurement cue per utterance. It prioritizes specific words like “pinch” over “to taste”. With word timestamps it seeks to the cue and up to 0.8 seconds on either side. With only segment timings it uses the midpoint and up to two extra frames at 20% and 80% of a vague phrase. Extra frames require available capacity and a segment longer than one second. The review pass checks the cook’s words for a change in the carrots before milk is mentioned. The app cannot feel texture.

CLIP scores frame crops against a small set of cooking prompts. The stored text embeddings are computed once using build_prompts.py and the corresponding text encoder. Similarities are used for ranking only. Poor frame quality, weak matches and small score margins trigger review. The thresholds are heuristics, not calibrated accuracy measures. The visual model can misclassify unfamiliar dishes, occlusions and off-center hand gestures. The user can select a neighboring frame or edit the displayed cue.

The recipe, steps, transcript and workflow result are persisted locally. The video studio reads the saved recipe again when reopened. Jobs run in-process and can be interrupted by a restart. The older cookbook can display, edit and delete recipes. Keep this prototype on localhost.

[Strands graph documentation](https://strandsagents.com/docs/user-guide/sdk/multi-agent/graph-components/)
