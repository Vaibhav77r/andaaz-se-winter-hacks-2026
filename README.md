# 🍲 Andaaz Se — Winter Hacks 2026

> From “thoda sa” to actionable recipes — preserving the knowledge behind traditional home cooking with multimodal AI.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white) ![AWS](https://img.shields.io/badge/AWS-Strands%20Agents-FF9900) ![AI](https://img.shields.io/badge/AI-Multimodal-8A2BE2) ![FFmpeg](https://img.shields.io/badge/FFmpeg-Media%20Processing-007808) ![Hackathon](https://img.shields.io/badge/Winter%20Hacks-2026-blue)

## 📖 Overview

Andaaz Se is an AI-powered cooking assistant that transforms cooking videos into editable, evidence-linked recipes. It combines spoken instructions with visual cues so beginners can understand not only what to do, but also what a cooking step should look like.

Built for **Winter Hacks 2026**, the project celebrates traditional cooking knowledge while making it more accessible to students, beginners and people living away from home.

## 🎯 Problem Statement

Traditional recipes often rely on expressions such as “thoda sa,” “andaaz se,” or “चिमूट.” A transcript alone cannot capture a hand gesture, the texture of an ingredient or the visual moment when food is ready for the next step.

Andaaz Se bridges this gap by connecting speech with relevant video frames and allowing users to review uncertain instructions rather than presenting guesses as facts.

## ✨ Key Features

- Record or upload a cooking video.
- Select the language for speech recognition.
- Extract spoken cooking instructions and relevant video frames.
- Identify ingredients, quantities and suggested cooking actions.
- Align visual evidence with spoken instructions using available timestamps.
- Prioritize nearby frames when ambiguous quantity expressions are spoken and word timings are available.
- Review and correct uncertain measurements through an editable interface.
- Print a practical cooking checklist.
- Inspect actual agent execution results in the AWS workflow tab.
- Run the demonstrated AI workflow locally, with optional Amazon S3 and Amazon Transcribe integration.

## 🧠 How It Works

1. The user records or uploads a cooking video and selects its language.
2. Whisper extracts spoken instructions and timing information.
3. FFmpeg extracts relevant frames within speech intervals.
4. CLIP suggests visual cues associated with cooking moments.
5. A five-node Strands Agents graph coordinates speech, frame analysis, ingredient extraction, alignment and review.
6. The user compares the suggested instructions with the original evidence, corrects uncertainties and prints the recipe checklist.

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Record or upload cooking video] --> B[Speech analysis - Whisper]
    A --> C[Frame analysis - FFmpeg and CLIP]
    B --> D[Ingredient extraction]
    B --> E[Speech and visual alignment]
    C --> E
    D --> E
    E --> F[Review and uncertainty flags]
    F --> G[Editable recipe studio]
    G --> H[Printable cooking checklist]
```

This diagram illustrates the conceptual data flow of the five-node agent workflow.

## 🛠️ Technology Stack

| Component | Technology |
| --- | --- |
| Backend runtime | Python 3.12 |
| Agent orchestration | AWS Strands Agents Python SDK |
| Speech recognition | Whisper / faster-whisper |
| Visual analysis | CLIP, OpenCV |
| Media processing | FFmpeg, PyAV |
| Model runtime | ONNX Runtime |
| Cloud hosting setup | Amazon EC2, Ubuntu, systemd |
| Optional cloud services | Amazon S3, Amazon Transcribe |
| Sample narration | Piper |
| Version control | Git and GitHub |

## ☁️ AWS Integration

The demonstrated workflow uses the open-source **Strands Agents SDK** locally to coordinate five processing stages. The AWS workflow tab displays actual execution results.

An EC2 deployment setup is also provided in the project deployment materials. Optional S3 and Amazon Transcribe integrations support a cloud-based media workflow. The recorded demonstration uses the local Strands path; it does not claim that the optional managed services were used in that run.

## 🚀 Getting Started

### Clone the repository

```bash
git clone https://github.com/Vaibhav77r/andaaz-se-winter-hacks-2026.git
cd andaaz-se-winter-hacks-2026
```

### Backend prerequisites

- Python 3.12
- FFmpeg available on PATH
- Internet access for initial dependency and model downloads

From the project root, install the backend dependencies and prepare the models:

```bash
cd backend
python -m venv .venv
```

Activate the environment on Windows CMD:

```bat
.venv\Scripts\activate.bat
```

On Linux/macOS:

```bash
source .venv/bin/activate
```

```bash
python -m pip install -r requirements.txt
python model_setup.py
```

These steps prepare the backend environment. Use the project's supplied launch configuration for the application and frontend.

### AWS EC2 deployment

The supplied deployment script `Andaaz-26.sh` targets a fresh Ubuntu Server 26.04 LTS x86_64 instance with the `ubuntu` login. It requires the complete EC2 deployment bundle, including the prebuilt frontend and systemd service file.

From the directory containing the deployment script and bundle, run:

```bash
bash Andaaz-26.sh
```

Check the service and health endpoint on the instance:

```bash
sudo systemctl status andaaz-se.service
curl http://127.0.0.1:8000/api/health
```

For the private deployment, create an SSH tunnel from your computer using your own key and instance address:

```bash
ssh -i YOUR_KEY.pem -L 8080:127.0.0.1:8000 ubuntu@YOUR_EC2_HOST
```

Open `http://127.0.0.1:8080/studio` in your browser while the tunnel is active.

Never commit AWS credentials, private keys or secret environment variables to GitHub.

## 🍽️ Demonstration: Gajar Ka Halwa

The illustrated sample demonstrates the difference between explicit and ambiguous quantities:

- **Milk:** The spoken instruction specifies half a liter, which is preserved.
- **Cardamom:** The spoken instruction says “a little.” A visual cue suggests a pinch, but the amount remains open for user confirmation.

The documented demonstration linked **six spoken moments to frames** and flagged **five amounts for review**. These are results from the sample run, not a general accuracy benchmark.

## 🌟 What Makes Andaaz Se Different?

Unlike a transcript-only recipe generator, Andaaz Se connects instructions to visual evidence. It preserves explicit measurements, surfaces uncertain ones and gives the user control over the final recipe. The goal is to assist human judgment rather than replace it.

## ⚠️ Limitations

- Visual matches are suggestions and may miss brief gestures.
- Recognition quality depends on audio, language and video quality.
- Ambiguous measurements require human confirmation.
- The sample is an illustrated recording with synthetic speech, not original family footage.

## 🔮 Future Enhancements

- Broader regional language support.
- Improved gesture and ingredient recognition.
- Personalized digital family cookbooks.
- Recipe scaling with confirmed measurements.
- Improved mobile accessibility.

## 🤖 AI and Media Disclosure

OpenAI ChatGPT / Codex assisted with code, tests, documentation and the demonstration. ChatGPT image generation supplied the illustrated cooking scenes and cookbook covers. Piper synthesized sample speech and narration. The example contains no original family footage. See [CREDITS.md](CREDITS.md) for tools and attributions.

## 👨‍💻 Developer

**Vaibhav Rane**

GitHub: [Vaibhav77r](https://github.com/Vaibhav77r)

Built for **Winter Hacks 2026**.

---

*Preserving the art of cooking, one gesture at a time.*
