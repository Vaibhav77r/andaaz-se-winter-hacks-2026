<<<<<<< HEAD
# Andaaz Se | Winter Hacks 2026

How much is “thoda sa”? A first-time cook can replay Dadi’s pinch of cardamom, check how the carrots should look before adding milk and save a family recipe for next winter.

[Watch the 1:49 demo](submission/Andaaz-Se-Demo.mp4) · [Project write-up](submission/WRITEUP.md) · [EC2 deployment](EC2.md) · [Credits](CREDITS.md)

## Try the studio

Use 64-bit Python 3.12. On Windows double-click **Start-Andaaz-Se.bat** or run the following from the repository root.

```bash
python launch.py
```

The first launch installs Python dependencies and downloads about 165 MB of model files. The React build is included. Open [the studio](http://127.0.0.1:8000/studio) and choose **Try sample**. The example uses synthetic speech and illustrated scenes. If model downloads fail, only the exact bundled example has prepared annotations.

1. Replay **Stir** to see when the cook adds milk. The speaker specifies half a litre.
2. Compare the frames under **Season**. A pinch is visible, but the weight stays open for confirmation.
3. Edit a cue, save it and open **Cook along** for a printable checklist.
4. Open **AWS workflow** for the five node results. With the cook’s permission you can also record or upload a video in English, Hindi or Marathi.

## How AWS fits

The [Strands Agents graph](backend/app/agents/winter.py) coordinates speech, frame analysis, ingredients, alignment and review. Whisper timestamps speech, FFmpeg samples frames near measurement words and CLIP suggests actions. The user can correct a match. A short gesture can still be missed.

The video shows the local Strands workflow. The private EC2 deployment runs the same model pipeline on the server. On EC2, recordings and SQLite data reside on the instance. Access requires an SSH tunnel. The prototype has no production authentication. Keep the app port private. The optional S3 and Amazon Transcribe path was tested with mocked calls. The older audio and photo demos are simulations in the default mode.

## Development

The app uses React, TypeScript, FastAPI and SQLite. See [architecture](docs/system_architecture.md). After setup, run the backend tests with the project Python environment activated and the frontend tests with Node.js and npm installed.

```bash
cd backend
python -m pytest -q
cd ../frontend
npm ci
npm test
npm run build
```

The EC2 version passed 43 backend tests and 9 frontend tests in a local Linux environment. Real recordings still require review. Source and media acknowledgements are in [credits](CREDITS.md).
=======
# andaaz-se-winter-hacks-2026
Andaaz Se – An innovative project built for Winter Hacks 2026. 
>>>>>>> e482249763a4dfcf77d739a8dabd4e9ee7d4c450
