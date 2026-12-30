# Gesture Control

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-0097A7?logo=mediapipe&logoColor=white)
![Qt](https://img.shields.io/badge/Qt-41CD52?logo=qt&logoColor=white)
![OpenAI API](https://img.shields.io/badge/OpenAI%20API-412991)

Control YouTube, draw over the video, and ask GPT about what is on screen, using only your hand and a webcam.

Built with Python, OpenCV, MediaPipe, Qt and the OpenAI API.

## Set up

You need Python 3.10 or newer and a webcam. Macs need an Apple chip (M1 or later), because MediaPipe no longer supports Intel Macs.

```bash
git clone https://github.com/SafaSalam/gesture-control.git
```

```bash
cd gesture-control
```

```bash
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on macOS and Linux, or `.venv\Scripts\activate` on Windows. Then:

```bash
pip install .
```

To use the AI gesture, set your [OpenAI API key](https://platform.openai.com/api-keys) in the same terminal. Everything else works without one.

| System | Command |
| --- | --- |
| macOS, Linux | `export OPENAI_API_KEY="your key"` |
| Windows PowerShell | `$env:OPENAI_API_KEY="your key"` |

## Use

```bash
gesture-control
```

The first run downloads the 8 MB hand model. Then open a YouTube video and **click it once**: play, seek, mute and next are sent as key presses to whichever window has focus.

Hold a gesture until the ring fills. Lower your hand before making the same gesture again.

| Gesture | Control mode | Draw mode |
| --- | --- | --- |
| Open palm | Play / pause | Move without drawing |
| Point left / right | Back / forward 10 s | Draw |
| Point any other way | | Draw |
| Fist | Mute / unmute | Erase |
| Thumb up | Volume up | Undo |
| Thumb down | Volume down | Clear drawing |
| Three fingers | Next video | Next colour |
| Victory | Switch to Draw | Switch to Control |
| Rock sign (index and pinky) | Ask AI | Ask AI |

When an answer is open, an open palm closes it. Volume is your computer's volume.

Pause or quit from the red tray icon, or press Ctrl+C in the terminal.

### Options

| Option | What it does |
| --- | --- |
| `--dry-run` | Print player actions instead of pressing keys. Good for practice. |
| `--camera 1` | Use another camera |
| `--screen 1` | Use another screen |
| `--no-preview` | Hide the webcam picture |
| `--prompt "..."` | Change what the AI is asked |
| `--model NAME` | Use another OpenAI model with image input (default `gpt-6.2-sol`) |

## Privacy

Webcam pictures are processed on your computer and never saved or sent. The rock sign sends one screenshot of your whole screen, with your drawing, to OpenAI. The webcam preview is hidden first. Close anything private before you use it. OpenAI charges your account for each question.

## If something does not work

- **macOS:** in System Settings, Privacy & Security, allow your terminal under Camera, Accessibility (key presses) and Screen Recording (Ask AI), then restart the terminal. If the overlay does not appear over a full-screen video, use YouTube's theater mode.
- **Linux:** use an X11 session. Wayland blocks key presses and screenshots from apps like this one.
- **Gestures are missed:** face a light, keep your whole hand in view, and stay within about a metre.
- **YouTube does not react:** click the video once so its window has focus.

## How it works

```mermaid
flowchart LR
    A[Webcam] --> B[MediaPipe finds the hand]
    B --> C[Which gesture is it?]
    C --> D{Held long enough?}
    D -- Control mode --> E[Key press to YouTube]
    D -- Draw mode --> F[Drawing over the video]
    D -- Rock sign --> G[Screenshot to OpenAI]
    G --> H[Answer on screen]
```

## Develop

```bash
pip install -e ".[dev]"
```

```bash
pytest
```

The tests need no webcam, display or API key.

| File | Job |
| --- | --- |
| `gestures.py` | Hand landmarks to a gesture |
| `hold.py` | Hold times and repeats |
| `controller.py` | What each gesture does |
| `canvas.py`, `smoothing.py` | Drawing |
| `tracker.py`, `model.py` | Webcam and MediaPipe |
| `overlay.py` | The on-screen layer and screenshots |
| `player.py`, `ai.py` | YouTube keys and OpenAI |
| `app.py` | Puts it together |
