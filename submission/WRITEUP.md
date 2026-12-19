# Andaaz Se | Winter Hacks 2026

## The problem

For a student making gajar ka halwa away from home, “thoda sa” is a frustrating instruction. Dadi may be showing a pinch as she says it. Even a perfect transcript will miss her fingers. It may also lose the moment when the carrots turn glossy and soft enough for the milk.

## What we built

Andaaz Se turns a cooking video into a recipe a beginner can check against the original recording. Record or upload a clip, select the language and review a row of cooking moments. Each moment pairs a spoken line with its frame, a suggested action and an editable instruction. When the speech recognizer supplies word timings, we prioritize the moment the cook says “a little” or “चिमूट” and sample nearby frames. The cook can compare nearby frames, save a correction and print a checklist.

The illustrated example shows why this matters. The voice specifies half a liter of milk, so we keep that measurement. It says only “a little” for the cardamom. The image suggests a pinch, so we show the gesture and leave the amount open for confirmation.

## How we used AWS

The demonstrated version runs the open-source Strands Agents Python SDK locally. A five-node graph coordinates speech, frame analysis, ingredient extraction, alignment and review. FFmpeg extracts frames within speech intervals. Whisper handles local speech recognition and CLIP suggests visual cues. The AWS workflow tab shows the actual execution results. The demonstrated run linked six spoken moments to frames and flagged five amounts for review.

We also opened the studio on a private Ubuntu 26.04 EC2 instance through an SSH tunnel. The server stores the cookbook on its own disk. S3 and Amazon Transcribe are optional integrations. The recorded demonstration uses the local Strands path. Image matches are suggestions and short gestures can be missed.

## AI and media disclosure

OpenAI ChatGPT / Codex assisted with code, tests, documentation and the demo. ChatGPT image generation supplied the cooking scenes and cookbook covers. Piper synthesized the sample and narration. The example is an illustrated recording with synthetic speech. It contains no original family footage. See CREDITS.md for tools and attributions.
