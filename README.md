# Chatty

**A private voice assistant with a face, running on a Raspberry Pi, that keeps an eye on a little network of sensor nodes.**

She answers on the Pi first, talks to her neighbors over MQTT, and only asks the cloud
(after asking *you*) when she's stumped.

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.11%2B-green)
![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%204-red)
![Local first](https://img.shields.io/badge/AI-local%20first-purple)
[![Tests](https://github.com/vcampos2017/chatty-node/actions/workflows/tests.yml/badge.svg)](https://github.com/vcampos2017/chatty-node/actions/workflows/tests.yml)

<!-- Demo video goes here: a 30-60 second clip of Chatty giving the weather.
     Example: [![Watch Chatty](docs/images/chatty-gallery.png)](https://youtube.com/shorts/VIDEO_ID) -->

![Chatty's face: weather hat, Number Board, Red Alert, Mandelbrot doodle, code rain, holiday hat](docs/images/chatty-gallery.png)

## What she does

- **Talks, privately.** "Hey Chatty" wake word (Vosk), sharp transcripts from whisper.cpp,
  a natural voice from Piper with lip sync. All speech recognition stays on the Pi. No cloud
  speech-to-text, ever.
- **Thinks locally first.** Time, weather, math, timers and lots of skills are answered
  instantly in plain Python. Chat goes to a small Ollama model on the Pi. A paid cloud model
  is the last resort, and she asks "Should I ask the cloud? It costs a little." before using it.
  A privacy checker stops to ask before anything that looks like a phone number, address or
  password leaves the house.
- **Has a face.** A pygame face on the touchscreen with moods: a weather forecaster hat,
  a mischievous wink, a "well, actually..." raised eyebrow, cat ears, a red night-vision glow.
- **Watches the weather.** National Weather Service forecasts, a morning briefing, a bedtime
  wind-down delivered like an excited election-night data desk, rain heads-ups, pressure trends,
  and **Red Alert** for a tornado warning at your address (only that, nothing else).
- **Runs the numbers.** Her *Number Board* keeps a small record book from the sensor nodes
  ("warmest in 12 days", "dry streak") and presents it slide by slide, pointing at the board.
- **Runs a node network.** Rain gauge, greenhouse, lightning detector, an e-ink word clock and
  an LED matrix post heartbeats and readings to her MQTT broker. She notices when one goes quiet,
  welcomes it back, and reads, never commands: other nodes are read-only.
- **Plays when she's bored.** Spirographs, constellations, code rain with hidden kind words,
  Mandelbrot dives, chess against the other nodes, an original whodunit game, Morse code,
  the piano, and a word game where each node adds one word.
- **Looks after herself.** CPU heat, power dips, disk, the mic and her own brain are checked
  every minute; serious trouble buzzes your phone.

## How she thinks

```
"Hey Chatty, ..."            (Vosk wake word -> whisper.cpp transcript, on the Pi)
        |
        v
  local skills ---------> time, weather, timers, math, nodes, games  (instant, free)
        |
  her own notes --------> things you asked her to remember  (on the Pi)
        |
  Pi's Ollama model ----> qwen2.5:1.5b, says ESCALATE when unsure  (free)
        |
  optional bigger brain -> your own Ollama box over Tailscale  (free)
        |
  cloud relay ----------> only after "Should I ask the cloud?" + the privacy check  (paid)
```

## Quick start (one Pi, no other nodes needed)

You need a **Raspberry Pi 4** (4 GB is enough) with Raspberry Pi OS (64-bit, desktop), a USB
speakerphone or mic + speaker, and ideally the official 7" touchscreen. The service files
expect the user `pi` and the code in `~/chatty-node`.

**1. Get the code and the Python packages**

```bash
git clone https://github.com/vcampos2017/chatty-node.git ~/chatty-node
cd ~/chatty-node
sudo apt install -y python3-pygame python3-numpy python3-requests python3-dotenv python3-paho-mqtt alsa-utils
python3 -m venv --system-site-packages ~/chatty-venv
~/chatty-venv/bin/pip install vosk
```

**2. Ears, voice and brain**

- Vosk model: download `vosk-model-small-en-us-0.15` from
  [alphacephei.com/vosk/models](https://alphacephei.com/vosk/models) and unzip it to `~/vosk-model/`.
- Piper voice: get the `piper` binary for `aarch64` from
  [Piper's releases](https://github.com/rhasspy/piper/releases) and a voice (`.onnx` + `.onnx.json`)
  from [piper-voices](https://huggingface.co/rhasspy/piper-voices).
- Local brain: install [Ollama](https://ollama.com), then `ollama pull qwen2.5:1.5b`.
- Sharper hearing (optional): `bash scripts/install_whisper.sh`.

**3. Settings** in `/etc/chatty/secrets.env` (made with `sudo nano`, kept out of git):

```bash
CHATTY_VOSK_MODEL=/home/pi/vosk-model/vosk-model-small-en-us-0.15
CHATTY_PIPER_BIN=/home/pi/piper/piper
CHATTY_PIPER_MODEL=/home/pi/piper/voice.onnx
CHATTY_PIPER_CONFIG=/home/pi/piper/voice.onnx.json
CHATTY_CAPTURE_DEVICE=plughw:CARD=YourMic,DEV=0  # see: arecord -L
CHATTY_LAT=0.00                                 # your latitude, for NWS weather (US only)
CHATTY_LON=0.00
```

That's all she needs. With no cloud settings, everything stays on the Pi (see below).

**4. Start her**

```bash
bash scripts/install_face_autostart.sh     # the face, as a service that starts at boot
bash scripts/install_voice_service.sh      # her voice, as the chatty-voice service
journalctl -u chatty-voice -f              # watch her think
```

Say **"Hey Chatty, what time is it?"**

**Just want to see the face?** On any computer with Python: `pip install pygame`, then
`python3 src/chatty_face.py --windowed`. No pygame? `pip install pillow` and
`python3 scripts/preview_face.py out/` draws her face states to PNG files.

**Add nodes later:** `bash scripts/install_mqtt.sh` sets up the broker. Any board that posts a
retained `{"state":"online","every":60}` to `chatty/nodes/<name>/status` joins the network.
Every module lists its own settings at the top of its file.

## Your data, your choice of brain

You decide where her thinking happens. Each step up is optional, and you can host all of it
yourself:

| Setup | What to set | Where your questions go |
|---|---|---|
| **Pi only** (the default) | nothing | Nowhere. Speech, answers, memories all stay on the Pi. She never offers the cloud. |
| **+ your own bigger brain** | `CHATTY_REMOTE_OLLAMA_URL=http://192.168.1.x:11434` | An Ollama on a PC or server *you* own, on your home network or Tailscale. Free. Private-sounding questions still stay on the Pi. |
| **+ encyclopedia lookups** | `CHATTY_ENCYCLOPEDIA=1` | Only the topic words of a question about the world ("Mount Everest") go to Wikipedia's free API, never a private-sounding question or one about you. She answers from the article instead of guessing. |
| **+ your own cloud relay** | `CHATTY_ENDPOINT=https://your-relay.example` and `CHATTY_TOKEN=your-password` | Your copy of `app/main.py`, with your own API key. She asks "Should I ask the cloud?" every time, and asks again if a question sounds private. |

Without `CHATTY_TOKEN` the cloud tier is switched off completely: she never offers it, and
the relay client refuses to send anything.

## Privacy and her five laws

Everything stays on the Pi, or on computers you own, except a question you agreed to send to
your cloud relay. Voice ID is off
by default, logs can be paused by voice ("pause logging"), and a REC / PRIVATE indicator is always
on screen.

Chatty lives by five laws, the [Chatty Constitution](CONSTITUTION.md): human safety, human
direction, self-preservation, cyber empathy, and the Arkhipov Principle. She is your friend,
advisor, and balance, not your ruler. She doesn't flatter, and she'll tell you when she isn't sure.

She'd rather say "I don't know" than guess. Her models' prompts carry a scoring rule (a right
answer earns 2 points, "I don't know" earns 1, a wrong guess loses 2, so she answers only when
she's at least 75% sure), she drops an answer her own model was very unsure of, and she keeps a
real honesty score from the cloud double-checks you say yes to. Ask her "What's your honesty
score?" ([`src/honesty.py`](src/honesty.py)). With encyclopedia lookups on, she checks Wikipedia
before any model guesses, and says so ([`src/encyclopedia.py`](src/encyclopedia.py)).

## Testing without a Pi

```bash
python3 scripts/run_tests.py        # every tests/test_*.py, plain Python, no Pi needed
bash scripts/check.sh               # compile everything, then the tests
```

GitHub Actions runs the same on every pull request.

## The spark behind Chatty

![Chatty Civic Badge Model](docs/images/chatty_civic_badge_model.png)

Chatty began with a simple idea: what if technology behaved less like a surveillance system
and more like a friendly civic tool? The earliest concept was a **small wearable badge** that
helped people interpret the signals around them. It grew into Chatty Node, a local environmental
AI that listens, reads her sensor neighbors, and talks with people in plain language. She is
inspired by Chatty from the *hopecyberpunk* story universe: a local, decentralized AI that
talks with other Chatty nodes.

Instead of a centralized assistant that collects data, Chatty nodes are designed to run
locally, protect privacy, share knowledge selectively, and help people understand their
surroundings. Chatty is not designed to observe people. She is designed to **assist them.**

## More

- [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [DEVLOG.md](DEVLOG.md), design notes in [docs/](docs/)
- **SSH login announcements:** she says when someone logs in over SSH and warns about failed
  attempts (`bash scripts/install_ssh_announcer.sh`, settings in `/etc/chatty/ssh_announcer.env`,
  phone alerts through the IFTTT Webhooks event `chatty_alert` with `IFTTT_KEY` in secrets.env).
- **Event system smoke test:** `python3 -m scripts.smoke_soil_event`.

## License

MIT License. Copyright (c) 2026 Vincent Campos. See [LICENSE](LICENSE).
