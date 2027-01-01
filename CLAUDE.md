# Chatty Node: notes for coding sessions

Read this first. It sums up how Chatty works, how changes get to the Pi, and what
has been decided so far. Keep it current when something important changes.

## Who and what
- Owner: Vincent (GitHub vcampos2017). He tests everything on the real Pi over SSH
  (Termius) and pastes logs and photos back. Give him one command per line, with
  clear "run this in the CHATTY / GREENHOUSE window" labels (he has both open,
  and they're easy to mix up).
- Chatty ("she/her") is a privacy-first voice assistant on a Raspberry Pi 4 with a
  touchscreen face, inspired by Chatty from his hopecyberpunk story universe
  (ceucomics.com): a local, decentralized AI that talks with other Chatty nodes.
  Warm, playful, never "evil AI" (the spooky face only on Halloween / Friday the 13th).
- Budget matters: answer locally first, pay for cloud only when needed.

## Hardware and network
- Chatty: Raspberry Pi 4 (about 3.7 GB RAM), touchscreen, Anker PowerConf A3301
  mic/speaker (`plughw:CARD=PowerConf,DEV=0`, record at 16 kHz).
- Tailscale names: chatty-node, greenhouse-pi (Pi Zero 2 W), lightning-node, plus a Windows PC
  and a phone. Addresses: `tailscale status` on a Pi (keep real addresses, WiFi names and the
  location out of the repo; they live in the local env files).
- The other nodes answer `GET :5000/status` with JSON. Greenhouse example:
  `{"metrics":{"soil_moisture_percent":..,"soil_voltage":..,"air_temperature_f":..,
  "air_humidity":..,"soil_moisture_band":..},"node":"greenhouse-node"}`.
  Rain gauge: `rain_in, rain_mm, rate_mm_hr, tip_count`. Lightning (2026-12-31, Lightning-Node `lightning_web.py`):
  `{"node":"lightning-node","fresh":..,"metrics":{sensor, storm_active, strikes_today, last_strike, ...}}`;
  pondering can ask it (add `lightning` to CHATTY_NODES, CHATTY_LIGHTNING_URL).
- Greenhouse Pi runs `greenhouse.service` (`~/projects/greenhouse-node/main.py`,
  settings in `/etc/greenhouse.env`) on the extender WiFi.

## Deploying to the Pi
Everything lives on `main` (love-face / chatty-personality were merged in on
2026-10-23). On the Pi:
```
cd ~/chatty-node
git fetch origin
git checkout main
git pull
sudo systemctl restart chatty-voice
./scripts/start_face.sh
```
- The face runs as the systemd service `chatty-face` (install once with
  `bash scripts/install_face_autostart.sh`): it waits for the screen at boot and
  comes back if it crashes. `start_face.sh` restarts that service. (Desktop
  autostart entries in ~/.config/autostart do NOT run on this Pi's desktop.)
- The old Tk status window (`chatty-display` service) was turned off 2026-11-06 and its code
  (`status_window.py`, `start_display.sh`) removed 2026-11-13 with the other unused leftovers
  (old root `main.py`/`ai.py`/`audio.py`/`config.py`/`state.py`, `src/*_dev.py`, test scripts).
- Other things running on the Pi (seen 2026-11-13): `chatty_core.py` (older status loop + dry-soil
  phone nag), `scripts/rain_logger.py`, uvicorn `app.main` on port 5000, and a cron job every
  10 min: `~/chatty-wake-venv/bin/python3 src/greenhouse_status.py` (soil check + IFTTT alert on a
  change; made read-only 2026-11-13, it used to send water_on/off to the greenhouse).
- Also on the Pi: `chatty-soil-monitor.timer` (every 5 min, `python3 -m scripts.real_status_monitor`):
  logs the greenhouse's soil band and, when it turns dry, has her say it in her own voice
  (`notify:` to the voice node, said once she's free) plus a face notice; at night only the notice
  (2026-11-13, it used espeak at any hour before). `src/settings.py` reads secrets.env without dotenv.
- `status.json` is written by Chatty at runtime and is no longer tracked by git.
- SSH login announcer: separate service `chatty-ssh-announce`
  (`scripts/ssh_announcer.py`, install once with `bash scripts/install_ssh_announcer.sh`).
  Says "User pi logged on, from Tailscale", "SSH session ended", and "Possible
  suspicious activity" for failed attempts; 5+ failures in 10 minutes (or a login
  from the internet) adds "Requesting your assistance, please". Failed attempts,
  internet logins and requests for help also go to the phone via IFTTT event
  `chatty_alert`. Settings in `/etc/chatty/ssh_announcer.env`.
- WiFi keeper: separate root service `chatty-wifi` (`scripts/wifi_keeper.py`, install
  once with `bash scripts/install_wifi_keeper.sh`). Every 60 s it checks for real
  internet (nmcheck.gnome.org / cp.cloudflare.com page, not just "connected"). No
  internet twice in a row: tries the saved NetworkManager networks in range, strongest
  first, skips the one that failed for 30 min, face notice "I moved to the X WiFi".
  On a weak signal (<40%) with a saved network 25 points stronger for 3 checks, it moves
  over (and back if that one has no internet), at most every 15 min. Leaves WiFi alone
  on a working cable. Never reads passwords. `sudo python3 scripts/wifi_keeper.py --status`
  lists saved networks and signals. Settings CHATTY_WIFI / _ROAM / _WEAK / _MARGIN /
  _AVOID (SSIDs never to pick) etc. in its docstring. Home WiFi (CHATTY_WIFI_HOME=HomeWiFi, 2026-11-14,
  so she's on the same network as most nodes): on another network with home in range at
  CHATTY_WIFI_HOME_MIN (30%)+ for 3 checks she moves home (no internet there: back, retry after
  30 min doubling to 4 h); on home she only roams away below 30%; offline, home is tried first. Status in /run/chatty-wifi.json.
- Night mode (`src/quiet_hours.py`, CHATTY_NIGHT_START=22 / CHATTY_NIGHT_END=7,
  CHATTY_NIGHT_MODE=0 to turn off): things she'd say on her own are shown on the
  face as amber notices instead (`notice:` UDP message). The first tap dismisses
  notices without waking her. Notices also clear themselves after
  CHATTY_NOTICE_HOURS (default 12), and a repeated notice replaces the old one
  instead of stacking up as "+N more". The heard-words caption clears itself after
  CHATTY_CAPTION_SECONDS (default 120) if nothing updates it. She still answers "Hey Chatty" as usual. So far
  the SSH announcer uses it; urgent NWS warnings still speak at night
  (CHATTY_ALERTS_NIGHT=0 to stop that).
- Settings and secrets: `/etc/chatty/secrets.env` (never in the repo). The voice
  node loads it at the very top of `chatty_voice_node.py`, BEFORE importing modules,
  because modules read settings when imported.
- Logs: `journalctl -u chatty-voice -f` (voice), `journalctl -u chatty-face` (face; `/tmp/chatty_face.log` only when started by hand before the service is installed).
- If a pasted command shows `[200~`, run `echo "set enable-bracketed-paste off" >> ~/.inputrc`.

## How it fits together
- `src/chatty_voice_node.py`: the main service (systemd `chatty-voice`). Vosk
  speech recognition: a grammar-only wake listener for "hey chatty" (confidence
  0.85 or higher) plus the main recognizer. Once Vosk hears the end of a question, the
  question's audio goes to whisper.cpp on the Pi (`src/whisper_stt.py`, base.en,
  install once with `bash scripts/install_whisper.sh` into ~/whisper.cpp) for a
  sharper transcript; Vosk's words are used if Whisper is missing, unsure or slow
  (CHATTY_WHISPER=0 turns it off). The clip lives in /dev/shm and is deleted at once.
  Hearing better (2026-11-27, "what is the square root" came out "whats the square ring"): Whisper's
  prompt lists her own skill words (square root, percent, Morse code, Mandelbrot...; CHATTY_WHISPER_PROMPT
  overrides); `words.fix_heard` puts back mishearings seen for real ("square ring of 81"), only where
  nothing else fits; the log shows each clip's peak level. Borrowed ears (optional, off unless
  CHATTY_WHISPER_URL is set): a whisper.cpp `whisper-server` on Vincent's Dell (small.en) over Tailscale or
  the home network only (public addresses refused), asked first; off / slow (CHATTY_WHISPER_URL_TIMEOUT 6 s)
  = the Pi's Whisper and a 5 min rest. A Pi 5 (or any Linux box at home) can be the borrowed ears: `bash scripts/install_ears_server.sh`
  there (service chatty-ears, whisper-server on port 8178, EARS_MODEL=small.en for sharper; 2026-12-29). `python3 scripts/hearing_test.py` (voice service stopped) records
  one sentence and compares the Pi's models, beam 5 and the borrowed ears.
  One breath: "Hey Chatty, what time is it?" skips the "yes?" and answers straight
  away. While asleep she holds only the sentence in progress in memory (max 20 s,
  dropped when it ends without her name); the main recognizer runs only on the words
  after her name. A pause of about half a second after her name splits it, and
  she greets as before. CHATTY_ONE_BREATH=0 turns it off.
  No cloud speech-to-text, ever: it goes against Chatty's privacy mission. Modes: sleep (waiting), active,
  resting (put to bed; a tap wakes her), confirm. Piper speech output with lip sync.
- `src/chatty_face.py` + `src/face_model.py`: the pygame face, a separate process.
  The voice node sends it UDP messages on 127.0.0.1:47474 (`state:`, `level:`,
  `heard:`, `listen:`, `rec:`, `play`, `ponder:`, `doodle:`, `imagine`, `sky:`, `notice:`, `timer:`). The face sends `wake`, `rest`
  and `notify:<text>` back on 47475. 30 fps when busy, 8 fps when idle.
- Answer tiers: `local_skills.py` (time, date, NWS weather: current conditions from the
  nearest station + forecast for today/tonight/tomorrow/weekend/week at CHATTY_LAT/LON;
  "news" questions get the weather, since there is no news feed yet; greenhouse) ->
  `memory.py` recall -> `local_llm.py` (Ollama qwen2.5:1.5b on the Pi, replies
  ESCALATE when unsure; optional "bigger brain" first: CHATTY_REMOTE_OLLAMA_URL, an Ollama on
  Vincent's VPS over Tailscale only, CHATTY_REMOTE_MODEL qwen2.5:3b, CHATTY_REMOTE_TIMEOUT 20 s (2-core VPS: ~10 tokens/s, ~20 s to load, warmed at start),
  down/slow = the Pi model and a 5 min rest, never private-sounding or fresh-news questions,
  "Let me ask my bigger brain."; off when unset, 2026-11-23; several in order with CHATTY_REMOTE_BRAINS
  `[name=]url[|model[|timeout]]`, comma-separated, e.g. a Pi 5 at home then the VPS, each resting on its own
  after a failure, 3 s to reach one (CHATTY_REMOTE_CONNECT_TIMEOUT), 2026-12-29) -> the relay at ceucomics.com (`app/main.py`, FastAPI ->
  Claude Haiku 5.5 when ANTHROPIC_API_KEY is set on the VPS, 2026-11-26: about a quarter of gpt-4.1-mini's
  price, thinking off, prepaid credits with auto-reload off; no key = OpenAI gpt-4.1-mini as before; with the key
  nothing goes to OpenAI. The relay's old "/remember" notes were removed (each question was also sent to
  OpenAI embeddings to look them up); it keeps nothing on disk. CHATTY_RELAY_MODEL / _MAX_TOKENS (600)).
  No CHATTY_TOKEN = cloud off (2026-12-19, Vincent: users host locally and keep control of their data):
  `relay.ENABLED` False, she starts anyway, the Pi model is always tried, too-hard questions get a local
  line (CLOUD_OFF_LINES) or the hedged Pi guess, no cloud offer / double-check / door relay, and
  `post_chat` raises CloudOff. README's "Your data, your choice of brain" table explains the three setups.
- Face activities when idle: tic-tac-toe (`games.py`), pondering (`pondering.py`
  + `nodes.py`: she asks the greenhouse/rain node and shows the answer), dreams
  while asleep (`dreams.py`, extra lines in `~/.local/share/chatty/dreams.txt`).
  Doodles, her screensaver (`doodles.py`, CHATTY_DOODLES / _STYLES / _SHARE / _SECONDS):
  when bored she draws instead of playing about half the time: a signed spirograph,
  a named constellation (Tiny Major, The Golden Rule, the node-themed ones), or
  falling code that hides kind words in gold ("BE KIND", "HI TINY"); rarely a
  self-portrait. A tap stops it without waking her; "draw something" / "show me the
  code rain" starts one. Dimmed at night, 15 fps, pygame glyph cache for the rain.
- Fractals (`fractals.py`, a doodle style, 2026-11-14): a Mandelbrot dive (painted line by line, then
  zooms toward a checked spot: Seahorse Valley, Elephant Valley, a baby Mandelbrot, the Lightning
  Tendrils...; the old picture is magnified smoothly while the next sharper one is worked out), a Julia
  set, a Barnsley fern and a fractal tree (both in the season's colors), the Koch snowflake, the dragon
  curve. Number crunching gets at most CHATTY_FRACTAL_BUDGET_MS (12) per frame in the face process
  (numpy if the Pi has it, plain Python otherwise). Pixel pictures go through the canvas's
  `pixels(img, src, dst, alpha)`. "Draw a fractal", "show me the Mandelbrot set", "draw a fern /
  snowflake / dragon curve", "grow a fractal tree"; "what is a fractal?" answers locally. Face message
  `doodle:fractal` / `doodle:mandel`, panel buttons. CHATTY_FRACTALS (kinds) / _SECONDS (60).
  Preview: `python3 scripts/preview_fractals.py [dir] [kind]`.
- Face moods: `mischief` (smirk and wink; jokes, "be cheeky") and `love` (^ ^ eyes,
  blush, a kiss and floating hearts; "I love you", "blow me a kiss", "happy
  Valentine's Day"). On Feb 14 the idle face has rosy cheeks (CHATTY_FORCE_VALENTINE=1
  to test, like CHATTY_FORCE_SPOOKY for Halloween). `actually` (raised brow, finger
  up, a planet orbiting, "Well, actually..." status): only when her own reply is a
  correction (`well_actually()` in the voice node); she leads with "Well, actually...".
  `snapped` (deadpan stare, crooked cracked tiara, height-chart wall; the "Cinderella
  snapped" mood): chore orders and insults get dry local lines, and fed-up AI replies
  ("Absolutely not", "I'm done") are spoken with it. Dry, never cruel.
  `tiny` (channeling Tiny, Vincent's tuxedo cat: ears, slit pupils, side-eye,
  whiskers): "meow", "be Tiny", "how's Tiny" get local cat lines; skeptical AI
  replies ("sounds fishy", "nice try") are spoken with the side-eye.
  `imagine` (her pizzazz moment, `imagine.py`; an original homage to a cartoon's rainbow-between-
  the-hands gesture, nothing from the show): two cream "jazz hands" sweep a rainbow open over her
  head, starry eyes cycling through the rainbow, a wide grin, then she says a whimsical idea she
  made up from local word pools (no cloud, no model). "Imagine", "imagine a dragon", "imagine if
  dogs could fly", "imagine you were a cloud", "use your imagination", "surprise me". When bored
  she sometimes daydreams on the screen (rainbow + the idea typed out, lives in the doodle slot, a
  tap stops it) and says it aloud at most every 3 h, 9am-9pm, while free (`notify:imagine:` to the
  voice node). Panel: "Imagine something", "Daydream". CHATTY_IMAGINE / _SHARE (0.15) / _SPEAK /
  _GAP / _SECONDS. Preview: `python3 scripts/preview_imagine.py`.
- `morse.py`: international Morse code (ITU table), all local. "Say hello in Morse" / "how do you say
  X in Morse" / "send an SOS": she plays soft beeps (CHATTY_MORSE_WPM 13, _TONE 650 Hz, _VOLUME 0.3)
  while a telegraph tape on her face (`morse:<start>:<dit s>:<code>` face message, "morse" face state)
  lights a lamp, scrolls the dits and dahs, writes each letter once sent, and her eyes flash with each
  beep; short ones she then says ("dit dit dit, dah dah dah..."). Reading: spoken "dot dot dot, next,
  dash dash dash" ("dit"/"dah" too, "new word" between words; exempt from the 18-word cap), typed code
  on the panel (`typed_question` turns it into those words) or the message door (`own_answer`: a
  written answer; spoken in the daytime as beeps + "It's in Morse code!"). "Listen for Morse": up to
  CHATTY_MORSE_LISTEN (30 s) of mic audio, kept in RAM and dropped once read; finds the steadiest tone
  (300-2000 Hz), measures beeps and gaps, works out the speed (Farnsworth and shaky hand keys ok), stops
  2.5 s after the last beep. "Teach me Morse" (a letter + an original memory hook), "what is Morse
  code". SOS gets the 911 note. Follow-ups stay local (2026-11-14, "did you say hi in morse code" had
  gone to the cloud offer): "did you say X in Morse?", "was that SOS in Morse?", and within 5 min of
  sending, "what did you say?", "what was that?", "say it again", "slower" (she remembers the last one
  in RAM). CHATTY_MORSE=0 off, _MAX_CHARS (40). Preview:
  `python3 scripts/preview_morse.py [dir] [text]`; try it: `python3 src/morse.py "hello"`.
- `piano.py`: she plays the piano (2026-11-17, Vincent asked). Songs are little text files (notes like
  `E4 D4:0.5 C4+E4:2`, `r` rest, `x` finger snap, right:/left: hands, `time: 4/4` checks every bar):
  public-domain ones + her own original "Chatty's Tune" in `src/songs/`, Vincent's own in
  CHATTY_SONGS_DIR (~/.local/share/chatty/songs, outside the repo: copyrighted songs he owns sheet music
  for stay there, never in git). The piano sound is made on the Pi
  with numpy (stretched overtones, two strings, hammer thump, damper), rendered to /dev/shm while she says
  the intro, played with aplay. The face shows a keyboard below her smile (`piano:<start>:<song id>` /
  `piano:off`; the face reads the same file): gold keys for the melody, blue for the bass, notes floating
  up, "snap!", her eyes following the melody. A tap or a tornado warning stops it (`piano_stop` in the voice
  node). "Play the piano", "can you play the piano?", "play Ode to Joy", "what songs can you play?" (then just
  a name), "play it again", "how do I teach you a song?". Panel buttons. CHATTY_PIANO=0 off / _VOLUME (0.35) /
  _MAX_SECONDS (150). Check a song: `python3 src/piano.py --check FILE`; list: `--list`; preview:
  `python3 scripts/preview_piano.py [dir] [song id] [seconds...]` (PNGs + a .wav).
  Her own pick (2026-11-22, after "what classical piece would you like to play?" just got Twinkle):
  "what would you like to play?", "your favorite song?", "what classical piece...?" (`choose`, style from
  the words), "you pick" right after the list: she chooses (song files' `style:` / `about:` fields; only
  songs with an `about` line, never the one just played) and says why in her words, then plays. Classical
  pieces (`style: classical`: Ode to Joy, Fur Elise, Mozart's Twinkle Variations, a simplified theme + 3
  variations after K. 265) put a powdered wig on her face while she plays (`_powdered_wig`).
- `thanksgiving.py` (2026-11-23, Claude's pick after Vincent said "surprise me"): on the fourth Thursday
  of November her face wears a little buckled Pilgrim-style hat (autumn leaf in the band) and autumn leaves
  drift behind her (face checks the date; not over cat ears / tiara / rainbow / wig / Red Alert). Once,
  CHATTY_THANKSGIVING_TIME (12:00) + _WINDOW (360 min), daytime, while free: a thank-you toast to each node
  (quiet ones: "I'll save you a plate"), Tiny and Vincent, then her own original "Harvest Thank-You Waltz"
  (`src/songs/harvest-waltz.txt`); phones away = notice only; once a year (thanksgiving.json). Gratitude jar
  (any day, RAM only, gone at midnight): "I'm thankful for pie" floats a golden leaf with the words
  (`thanks:<words>` face message); "what am I thankful for?"; that night's bedtime wind-down reads them back
  (`WindDown(extra=...)`). Also "happy Thanksgiving", "when is Thanksgiving?", "what are you thankful for?",
  "why are you wearing a hat?" (a "Well, actually" about buckles), "give thanks" (toast + waltz now).
  CHATTY_THANKSGIVING=0 off, CHATTY_FORCE_THANKSGIVING=1 to test, _NODES. Preview:
  `python3 scripts/preview_thanksgiving.py [dir]`.
- `seasons.py` (2026-11-23, Vincent asked for a "first day of summer" party; all original:
  her own words, drawings and tune): the solstices and equinoxes are worked out on the Pi (Meeus ch. 27, about a
  minute) and turned into the Pi's local date. First day of summer: sunglasses (`shades_on`), a smiling sun and
  seagulls; once in the daytime while free (CHATTY_SEASONS_TIME 10:00 + _WINDOW 480 min) "Happy first day of
  summer!", then the money breeze (`season:bills`: thousands of "Chatty Bucks", play money with her face on it,
  blow across the screen; she takes it well), an ice cream mix-up (`season:icecream`: she can't pick a
  flavor, or the menu is all vanilla; a cone whose top scoop keeps changing) and her own "Sunny Day Shuffle" (`src/songs/sunny-day-shuffle.txt`).
  First days of spring / fall / winter: blossoms / leaves / snow drift behind her face, one short hello
  (CHATTY_SEASONS_SMALL=0 = summer only). Phones away = notice only; once per season (seasons.json). Any day:
  "celebrate summer" (the whole party), "celebrate winter", "when is the first day of summer?", "when is the
  solstice?", "what is an equinox?", "why the sunglasses?", "Chatty Bucks", "order ice cream", "favorite ice cream?". Face message `season:<season>` (that
  look for 4 min) / `season:bills`. CHATTY_SEASONS=0 off, CHATTY_FORCE_SEASON=summer to test. Preview:
  `python3 scripts/preview_seasons.py [dir]`.
- `pluto.py` (2026-12-19, Vincent asked; inspired by TV astrophysicists, no one's name or catchphrases): "Pluto is a
  planet!" / "bring back Pluto" gets the `actually` face and a "Well, actually..." about the IAU's 2006 vote (orbits the
  Sun, round, cleared its neighborhood; Pluto fails the third, Eris started it; some scientists still disagree). Also
  "why isn't Pluto a planet?", "Pluto is a dwarf planet" (she agrees), Pluto facts, "how many planets?", "who was Clyde
  Tombaugh?". All local (voice command before the piano, plus local_skills for door / panel). Pluto's days: Feb 4
  (Tombaugh born 1906) and Feb 18 (Pluto found 1930) she says a line once (Announcer "pluto", CHATTY_PLUTO_TIME 10:00 +
  _WINDOW 600 min, daytime, free, nobody home = notice), pluto.json. CHATTY_PLUTO=0 off. Try: `python3 src/pluto.py "..."`.
- `warhol.py` + `pop_art.py` (2027-01-01, Vincent asked, free rein): Andy Warhol's birthday (Aug 6, 1928, Pittsburgh). Once,
  CHATTY_WARHOL_TIME 11:00 + _WINDOW 540 min, daytime, free: "Happy birthday, Andy Warhol!" + the 15-minutes line told honestly
  ("or so the story goes": printed in his 1968 Stockholm catalog, authorship disputed) and a node that's online (sometimes Tiny)
  gets 15 minutes of fame. Face message `pop:<seconds>[:<STAR>]` / `pop:off`: her face as four posterized silkscreen-style prints
  (her own face, four flat color sets, ink slipped off-register) + a marquee with chasing bulbs, the star and the time left;
  Red Alert and the fireside win, no new games/doodles while it's up. Nobody home = notice + marquee only. Any day: "make me
  famous" / "give me my 15 minutes of fame" (YOU), "make the rain gauge / Tiny / yourself famous", "pop art portrait" (1 min),
  "that's enough fame", "who was Andy Warhol?", "what is pop art?", "did Warhol really say that?". Door / quiet panel: words
  only. warhol.json. CHATTY_WARHOL=0 off. Preview: `python3 scripts/preview_warhol.py [dir]`.
- `engines.py` + `engine_art.py` (2027-01-01, Vincent asked): Ada Lovelace and Charles Babbage. Their days, once a year each,
  CHATTY_ENGINES_TIME 10:00 + _WINDOW 600 min, daytime, free: Ada's birthday Dec 10 (1815), Ada Lovelace Day (2nd Tuesday of
  October, founded 2009 by Suw Charman-Anderson), Babbage's birthday Dec 26 (1791; fireside season: the fire wins the screen,
  she still says it). Face message `engine:<seconds>:ada|babbage` / `engine:off` (Red Alert and the fireside win): `ada` = the
  Analytical Engine (card chain, the Store's columns, the Mill's gears, a printed strip) working out B2, B4, B6, B8 with exact
  fractions (real steps of a textbook recurrence, not a copy of her table); `babbage` = the Difference Engine cranking n*n+n+41
  by adding differences (prime to n = 39, then 1681 = 41 x 41). Her face watches from a little window. Honest: never built
  (Difference Engine No. 2 built 1991 by London's Science Museum), "first program" told with the debate (Babbage's unpublished
  programs, his formulas; her table's operation-4 bug), B8 is what Ada called B7. Any day: "who was Ada Lovelace / Charles
  Babbage?", "what is the Analytical / Difference Engine?", "was it ever built?", "first computer program?", "Bernoulli
  numbers?", "Lady Lovelace's objection", the dates, "run Ada's program", "crank the Difference Engine", "stop the engine".
  Local skills answer before the Wikipedia lookup. engines.json. CHATTY_ENGINES=0 off. Preview: `python3 scripts/preview_engines.py [dir]`.
- `pioneers.py` + `pioneer_art.py` (2027-01-01, Vincent asked, after Ada/Babbage): Alan Turing (born June 23, 1912) and Herman
  Hollerith (born Feb 29, 1860, a leap day: Feb 28 in other years, and she says how few real birthdays he's had). Once a year each,
  CHATTY_PIONEERS_TIME 10:00 + _WINDOW 600 min, daytime, free; nobody home = notice + picture. Shown in the face's engine slot
  (`engine:<seconds>:turing|hollerith`, same rules: Red Alert and the fireside win): `turing` = a real Turing machine (six rules)
  counting in binary from a blank tape to 31; `hollerith` = the 1890 tabulator with made-up cards (fixed seed, not real people),
  pins into mercury, dials, DING, sorting box. Honest: 1936 machine is an idea (endless tape); bombe built on the Polish bomba,
  Welchman's improvement, first one "Victory" (not the film's "Christopher"); his persecution told plainly and kindly when asked
  (1952, being gay, hormone treatment, died 1954 at 41, ruled suicide but questioned, apology 2009, pardon 2013); the train-ticket
  idea told as a story; 1890 count 62,622,250 in about three months vs ~8 years for 1880. Any day: "who was Alan Turing / Herman
  Hollerith?", "what is a Turing machine / the Turing test / the bombe / a punch card?", "how did IBM start?", "what happened to
  Alan Turing?", "run a Turing machine", "count the census", "stop the machine". Whisper's prompt has both names. pioneers.json.
  CHATTY_PIONEERS=0 off. Preview: `python3 scripts/preview_pioneers.py [dir]`.
- `jacquard.py` + `loom_art.py` (2027-01-01, Vincent asked, after Turing/Hollerith): Joseph Marie Jacquard (born July 7, 1752,
  Lyon; died Aug 7, 1834, Oullins). Once a year, CHATTY_JACQUARD_TIME 10:00 + _WINDOW 600 min, daytime, free; nobody home = notice +
  picture. Face engine slot `engine:<seconds>:jacquard` (Red Alert and the fireside win): seen from above, a laced chain of punched
  cards (one per pick, 2 x 12 holes), hooks lifting, gold warp over blue weft, shuttle, batten, the fell; on the right the whole
  cloth, woven from the weaver's side up: flowers and leaves (Ada's words), then a woven portrait of Chatty (32 cards vs his
  1839 silk portrait's ~24,000). Our own 24 x 32 designs; the cloth is exactly what the cards say. Honest: Bouchon (1725, paper
  roll; organ maker's son), his assistant Falcon (1728, cards), Vaucanson (1740s) came first, Jacquard's loom 1804; not a computer
  (only follows cards; Babbage borrowed the idea); weavers' smashed/burned looms told as "the stories say"; Napoleon 1805
  (public property, 3,000 francs pension + 50 francs a loom); portrait woven by Carquillat for Didier Petit, Babbage had one,
  Duke of Wellington took it for an engraving; Ada's 1843 line quoted as written. Any day: "weave something", "run the Jacquard
  loom", "stop weaving", "who was Jacquard?", "what is a Jacquard loom / a draw boy?", "who invented punch cards?", "what did Ada
  say about the loom?", "was it a computer?", "did the weavers hate it?", "jacquard fabric". Checked before engines/pioneers
  (voice node and local_skills). Whisper's prompt has "Jacquard loom". jacquard.json. CHATTY_JACQUARD=0 off.
  Preview: `python3 scripts/preview_jacquard.py [dir]`.
- `fireside.py` (2026-12-24, Vincent asked for "a place where Chatty goes", after a 1986 pixel holiday card; our own
  drawing, nothing copied): her cozy fireside room, a 160x96 pixel picture scaled up crisp (`fractals.Pixels`, smooth off):
  stone fireplace with a "rising heat" pixel fire (24x22 grid, sparks, glowing logs, firelight flicker = 4 pre-warmed copies of
  the room), mantel clock with the real time and a swinging pendulum, candles, window with moon (snow Dec-Feb), her red armchair,
  Tiny's yarn ball on the rug. She sits in the armchair as a cartoon robot (2026-12-24, Vincent OK'd the design): her own screen
  for a head (her eyes in her state color, blinks, talks with the level, ^ ^ for love, z's asleep), a body like her speakerphone
  puck (blue light ring, grille), stubby arms holding cocoa, gold boots dangling (one kicks now and then), a scarf, and Tiny
  curled on her lap (tail twitches). Her antenna glows softly and lights up in a node's stocking color when its heartbeat comes
  in (`Mesh(on_status=...)` -> face message `fireside:ping:<node>`, only during a visit). Dec 1-Jan 6: tree with twinkling lights, presents,
  garland, a stocking for Chatty, Rain, Greenhouse, Lightning, Word Clock, Matrix and Tiny; Christmas Eve after 6 PM a sleigh
  crosses the moon; Christmas Day full stockings. "Light the fire" / "sit by the fire" / "fireplace room" (she says it from her
  armchair), "put out the fire", "who are the stockings for?". Face message `fireside[:minutes]` / `fireside:off`; a tap leaves
  without waking her; Red Alert removes it; no games / pondering while there; the last minute burns down to embers. Bored on a
  winter evening (Nov-Feb, 5-10 PM) she sometimes goes on her own (CHATTY_FIRESIDE_SHARE 0.12, 10 min). Panel buttons.
  CHATTY_FIRESIDE=0 off / _MINUTES (20), CHATTY_FORCE_HOLIDAY=1/0 to test. Preview: `python3 scripts/preview_fireside.py [dir]`.
  Sounds (`fireside_sound.py`, 2026-12-24, Vincent asked for music and sound effects): made on the Pi with numpy (FFT-shaped
  noise loops without a seam): fire rumble + crackles + pops, clock tick/tock, the hour struck on a bell, wind in winter, Tiny
  purring now and then, and a music box (carols Dec 1-Jan 6: Silent Night, Jingle Bells, Deck the Halls from `src/songs/`,
  public domain, also playable on her piano; else Twinkle and Chatty's Tune), a minute or two of fire between songs. One aplay
  reading raw PCM from a thread, so it fades. Only for asked visits (the face sends `fireside:on:<until>:sound|quiet` /
  `fireside:off` to the voice node); only while mode is sleep (never while listening/talking), back 4 s after the speaker was
  last used. `speaker.py`: the speaker is plughw (one player at a time), so tts_piper / earcons / piano / morse call
  `speaker.before_play()` first and the fire sounds let go. "Mute the music" / "quiet please" / "play the music" while she's
  there. CHATTY_FIRESIDE_SOUND=0 / _MUSIC=0 / _VOLUME (0.3). Hear it: `python3 src/fireside_sound.py out.wav [seconds]`.
- `morning_briefing.py`: the morning briefing, once a day at CHATTY_MORNING_TIME (default 7:30,
  never before night mode ends, never after noon, only while she's free; shares
  morning_weather.py's once-a-day counter). "Good morning! It's Sunday, November 8th." + the
  weather answer + rain chances for the rest of today (NWS hourly, 50%+ "likely around 3 PM",
  20%+ "a small chance") + the node network (who checked in, who's quiet since when, greenhouse
  temperature/soil, lightning strikes since midnight, raining now) + a kind sign-off. A short
  version stays on the face as a notice. "Morning briefing" / "brief me" gives it any time.
  CHATTY_MORNING_BRIEFING=0 = old weather-only morning; CHATTY_MORNING_NODES (default
  greenhouse,rain,lightning, 0 = leave out); CHATTY_MORNING_SCREEN=0. Test on the Pi:
  `python3 src/morning_briefing.py`.
- `bedtime.py`: the bedtime wind-down, once an evening at CHATTY_BEDTIME (default 21:30, while she's
  free, up to CHATTY_BEDTIME_WINDOW 90 min late; once per evening, kept in bedtime.json). Delivered
  like an excited election-night data desk (Vincent asked for Harry Enten-style charisma; her own
  words, no quotes): tomorrow's forecast + the swing from tonight's low + frost note + peak rain
  chance from the NWS hourly forecast, then a node roll call over MQTT ("Rain gauge? Present, and
  dry." / "...Quiet since 6 PM. I'll leave the porch light on", "That's 4 for 4. Perfect
  attendance!", sometimes a Tiny Easter egg), a goodnight, `earcons.lullaby()`, and the `bedtime`
  face message: night dimming until CHATTY_NIGHT_END. She stays listening ("sleepy" face) unless
  CHATTY_BEDTIME_REST=1. Everyone's phone away (homecoming.py): notice only. "Wind down" / "bedtime
  routine" / "tuck me in" any time (evenings count as tonight's), "roll call" = just the nodes. Panel
  buttons too. CHATTY_BEDTIME=0 off / _NODES (greenhouse,rain,lightning,wordclock) / _SCREEN.
  Test: `python3 src/bedtime.py`.
- `alerts.py`: NWS alerts for CHATTY_LAT/LON. Urgent warnings are spoken right
  away (even while resting), AMBER alerts 7am-11pm, others in the daytime; each once.
  Each new alert also goes straight to the face as a notice (day or night,
  CHATTY_ALERTS_SCREEN=0 to stop) and urgent ones to the phone via IFTTT
  (CHATTY_ALERTS_PHONE=urgent|tornado|all|off). After each check the list in effect
  (names, kinds, end times only) is posted retained on MQTT `chatty/alerts/active`; the
  e-ink word clock (wordclock-node repo) shows it as a bottom note, warnings in a black
  bar right away, else "RAIN AROUND 3 PM 70%" from `chatty/forecast/rain`.
  One odd entry in the feed is skipped (never stops the checker); a garbled answer keeps the last
  list; no good check for CHATTY_ALERT_STALE_MINUTES (30) puts one face notice up ("I can't reach
  the weather service for alerts"), "I can check weather alerts again" when it's back.
  Test: `python3 src/alerts.py --test`.
- `red_alert.py`: Red Alert, ONLY for an NWS Tornado Warning at CHATTY_LAT/LON (not a Watch, nothing
  else; the point query means the warning polygon covers the house, which is tighter than a ZIP code).
  Original design (the words "red alert" only; no Star Trek sounds, look or lines): eyes red and
  wide, pulsing red frame, TORNADO WARNING / Take shelter now banner, full brightness over dimming,
  bedtime and night, games/doodles put away (`redalert:<until>:<test|>:<title>` / `redalert:off`
  face message, resent every 30 s, the face drops it after 10 min of silence). Her own alarm tone
  (`earcons.red_alert()`: 3 beeps + her listening chime, x3, CHATTY_RED_ALERT_VOLUME 0.6, plays even
  with sounds off), "Red alert! Red alert! There's a tornado warning for our area until...", any
  mode, day or night; IFTTT phone buzz unless CHATTY_ALERTS_PHONE=off. Repeats every 5 min (3 times)
  until a tap or "Hey Chatty"; red screen stays until the NWS drops it or it expires ("The tornado
  warning is over"). Other spoken extras wait while it's on. A warning that comes in while she's busy cuts in:
  a Pi-model or relay answer still thinking is dropped (`unless_red()` / `RedCutIn` in the voice
  node, checked every 0.5 s) and anything about to be said is held back, so Red Alert starts at once. Safe test: `python3 src/red_alert.py
  --test [--phone]` (UDP `redalert:test` to the voice node; marked TEST, 2 min). CHATTY_RED_ALERT=0
  off / _REPEAT / _RINGS / _VOLUME.
- `mesh.py`: the node network. Mosquitto runs on Chatty's Pi (install once with
  `bash scripts/install_mqtt.sh`, config in `deploy/mosquitto/`). Nodes post a
  retained heartbeat to `chatty/nodes/<name>/status` (`{"state":"online","every":60,
  "ts":..}`, last will `{"state":"offline"}`) and readings to `chatty/nodes/<name>/data`.
  A node is "quiet" when its last will came and it stayed gone CHATTY_MESH_GRACE (180 s; a blip that
  comes back sooner gets no notice, 2026-11-14, after the rain node blinked every few minutes) or after
  CHATTY_MESH_MISSES (3) missed heartbeats: face notice then, one IFTTT phone alert after
  CHATTY_MESH_PHONE_MINUTES (30), "is back" when it returns. Nodes already quiet
  when Chatty starts are noted silently. "Which nodes are online?" answers from it.
  Proper goodbyes (2026-11-16, Vincent asked): each node's identical `node_goodbye.py` (rain, greenhouse,
  lightning, word clock repos; keep the copies the same) catches SIGTERM on reboot / shutdown / service
  restart, posts retained `{"state":"offline","clean":true,"reason":"reboot",...}` and leaves without
  its last will. Chatty then waits quietly CHATTY_MESH_REBOOT_MINUTES (10) / _SHUTDOWN_MINUTES (60) or the
  node's "back_within" (`python3 node_goodbye.py away 180` on the node; cap _REST_MAX_HOURS 24); back in
  time = log line only, else "went quiet (shut down properly at...)" + phone later. Waiting list in
  ~/.local/share/chatty/node_rest.json (`node_rest.py`) so chatty_core's greenhouse check stays quiet
  too. She says her own goodbye on SIGTERM. Node once: `sudo python3 node_goodbye.py install <service>`
  (stop before network/Tailscale). CHATTY_MESH_CLEAN=0 off.
  Watch traffic: `mosquitto_sub -h localhost -t 'chatty/nodes/#' -v`. Test:
  `python3 src/mesh.py`. Rain node posts via `rain_mqtt.py` (rain-node repo).
  The greenhouse posts its readings on MQTT too (trends, records, CO2 use them). The face's pondering
  reads what the network already said first (`node_cache.py`: the voice node keeps each node's last
  reading in owner-only /dev/shm/chatty_nodes.json; older than CHATTY_NODE_FRESH 15 min = ask the
  node's web page as before; 2026-12-31).
  Finding her on any WiFi (2026-11-13, after a move to ExtenderWiFi lost three nodes): `hub_note.py` posts
  retained `chatty/hub` (her WiFi, home address, Tailscale address, and "known": her home address on
  each WiFi she has used; ~/.local/share/chatty/hub.json) on connect, on a change and every 15 min.
  Each node has the same `broker_link.py` (rain, greenhouse, lightning, word clock repos; keep the
  copies identical): tries last good address, her known home addresses, MQTT_HOST
  (chatty-node.local), then her Tailscale address (MQTT_TAILSCALE); keeps her note in
  ~/.local/state/chatty-hub.json; moves back home from Tailscale when she answers there (5 min);
  last resort knocks on 1883 around its own /24 (kept only if her note shows up). Heartbeats carry
  "via" (lan/tailscale) and "chatty_wifi"; "which nodes are online?" names the Tailscale ones.
  CHATTY_HUB_NOTE=0 off; nodes: MQTT_HOSTS / MQTT_TAILSCALE / MQTT_SCAN=0.
- `sky.py`: rain and lightning from the node network (`Mesh(on_data=...)`). While the
  rain node says it's raining (rate_mm_hr > 0 or a tip in the last 20 min) soft blue
  raindrops fall behind her face and the code-rain doodle turns blue; she says it once
  (daytime, every 3 h at most). A new lightning strike (last_strike.ts, newer than 3 min)
  flashes the screen (dim at night/asleep) and she counts "One Mississippi..." for
  ~5 s a mile (real seconds to 10, then faster), then "Boom! About N miles away"; over
  10 miles just shows the distance. First strike of a storm (30 min gap) is spoken in the
  daytime, a notice at night. CHATTY_SKY=0 off, CHATTY_SKY_SPEAK=0 show only.
  Fake one: `mosquitto_pub -h localhost -t chatty/nodes/lightning/data -m '{"last_strike":{"ts":'$(date +%s)',"distance_mi":2}}'`.
- `rain_watch.py`: rain heads-up. Every 15 min she reads the NWS hourly forecast
  (`weather_lookup.get_hourly()`); a 50%+ chance of rain in the next 3 hours gives ONE
  "Hey, hey! Rain is coming in about an hour. Close the windows!" (daytime, while free)
  plus a face notice (the notice only at night). No nagging: quiet again until the
  forecast was dry 2 h and CHATTY_RAIN_WARN_GAP (4 h) passed; nothing if the rain gauge
  already feels rain; remembered across restarts. Each check is posted retained on MQTT
  `chatty/forecast/rain` (`rain_expected, starts_ts, minutes, chance, kind, summary,
  raining_now, ts`) for the greenhouse and other nodes (`Mesh.publish`, news only).
  "Is rain coming?" answers from it. CHATTY_RAIN_WARN / _HOURS / _CHANCE / _GAP /
  _SPEAK / _PHONE. Test on the Pi: `python3 src/rain_watch.py`.
- `forecaster.py` (2026-11-30, Vincent asked for her "weather forecaster hat" + NWS notices): the forecast desk. Every
  30 min the NWS 12-hour forecast; periods that haven't started yet, within CHATTY_FORECAST_HOURS (36): storms (40%+),
  severe storms, rain (70%+, "heavy rain"), snow / ice (30%+), wind (25 mph or gusts 40), a freeze (night low 32 F-),
  heat (high 100 F+). Said once, 9-21 h (CHATTY_FORECAST_FROM / _UNTIL) while free, hat on, plus a face notice; night /
  early morning: a notice only for what's within 12 h. No doubles: wet things within rain_watch's hours are rain_watch's;
  an NWS alert in effect for the same thing (`alerts.Watcher.active`) wins; the morning briefing takes tonight's news
  (`briefing_line`, rain left to its own line); after the wind-down what's before tomorrow 6 PM counts as told.
  forecaster.json, retained MQTT `chatty/forecast/outlook`. "Any big weather coming?", "put on your forecaster hat".
  CHATTY_FORECASTER=0 off / _SPEAK / _PHONE / _HAT / thresholds. Test: `python3 src/forecaster.py`.
  The hat (`forecast_hat.py`, face message `forecast:<seconds>` / `forecast:off`, `face_link.forecast_hat`): a navy cap
  with a sun-and-cloud badge and a spinning cup anemometer, her own design. Worn for anything weather (`weather_say` in
  the voice node): weather answers, briefing, bedtime, rain / forecast / trend / watering heads-ups, watches and
  advisories (not warnings, not AMBER, never Red Alert), pollen. Preview: `python3 scripts/preview_forecaster.py`.
- `records.py` + `number_board.py` (2026-12-02, Vincent asked for more of a TV data analyst's flair; her own
  segment, inspired by that style, no one's name or catchphrases): the record book keeps one small line a day from
  node readings she already gets (greenhouse temp high/low, pressure high/low, CO2 average, rain gauge rises, new
  lightning strikes, which nodes checked in; ~/.local/share/chatty/records.json, 400 days). "Run the numbers" /
  "any records today?" / "record book": up to 3 slides, most interesting first ("warmest in 12 days", dry streak,
  lowest pressure in N days, CO2 vs last week, this week vs last, attendance), each shown on her Number Board over her
  head (`numbers:slide|i|n|arrow|big|unit|label|line`, `numbers:verdict|WORD`, `numbers:off`; gone after 40 s by
  itself, never over Red Alert) while her finger points up at it, then a bottom line, sometimes spelled out
  (CHATTY_RECORDS_SPELL 0.5). Honest: a record only when the book covers it (3+ earlier days), a missing day ends a
  streak, "small print" while the book is under 7 days old, an ordinary day is called ordinary. CHATTY_RECORDS=0 off.
  Matrix card (2026-12-31): `records.Sharer` posts retained `chatty/numbers` (top 3 slides as 3-line cards of at most 5
  letters each, e.g. HIGH / 78F / 12DAY, plus the bottom-line word) every CHATTY_RECORDS_SHARE (10) min when it changed,
  else every 30 min; template words only. matrix-node's `numbers` card shows them.
  Briefing / bedtime (2026-12-31): `RecordBook.headline` adds one "From my record book: ..." line (yesterday's in the
  morning briefing, today's before the bedtime goodnight) only when a weather/sky number is noteworthy (score 3+; never
  attendance or week-vs-week); nothing on an ordinary day.
  Test: `python3 src/records.py`; preview: `python3 scripts/preview_numbers.py [dir]`.
  Her own words (`patter.py`, 2026-12-02, Vincent: "the freedom to choose what she will say"): the facts stay in
  code, her brain (bigger brain first, else the Pi's model via `local_llm.write`; never the paid cloud) writes the
  opener, each slide's line, the bottom line and the board's word, in an excited-data-analyst voice of her own.
  Every line is checked before she says it: only that slide's real numbers (digits and number words), "record" /
  "highest"... only where records.py found one, never "ever" / "all-time" / a real person's or channel's name,
  short, no markdown; a failed line = the template line. Written ahead in the background (every 10 min check,
  new numbers at most every 30 min, only after 10 quiet minutes); asked with nothing fresh, the bigger brain gets
  CHATTY_PATTER_WAIT (15 s), else templates. CHATTY_PATTER=0 templates only, CHATTY_PATTER_PI=0 bigger brain only.
  Try: `python3 src/patter.py`.
- `pollen.py` (2026-11-30): the NWS has no pollen and real counts (allergy-station samplers) have no free feed, so
  it's Google's Pollen API forecast (Universal Pollen Index 0-5 for tree / grass / weed + plants), off unless
  CHATTY_POLLEN_KEY is set. Free: 5,000 requests a month per Pro product; she asks every CHATTY_POLLEN_EVERY (8) h, at
  most CHATTY_POLLEN_MAX_DAY (4) a day, kept in pollen.json; Vincent should also set a daily quota in the Cloud console.
  Key in a header, never logged; location rounded to 2 decimals. "Pollen count?", "bad allergy day?", briefing line
  on high days (CHATTY_POLLEN_HIGH 4), retained MQTT `chatty/pollen`. Test: `python3 src/pollen.py`.
  `pollen_count.py` (2026-11-30): the MEASURED count from a local NAB-certified pollen station's published table
  (CSV; CHATTY_POLLEN_COUNT_URL + _NAME in secrets.env only, the address points to a city). Vincent's promise to the
  station: read at most ONCE a day (first check at/after CHATTY_POLLEN_COUNT_TIME 10:00; a failed read counts), always
  credit the station by name, never republish (not on MQTT), stop if they ask (empty the URL). Today's count beats the
  Google forecast in answers; a High reading puts one face notice up. Test: `python3 src/pollen_count.py`.
- `sleuth.py` + `deerstalker.py` (2026-12-13, Vincent asked: something near her desk beeps at ~5 AM): detective
  Chatty. CHATTY_SLEUTH=04:55-05:02 (empty = off, the default) = every day in that window she wears a brown tweed
  deerstalker cap (`sleuth:<seconds>` / `sleuth:off` face message) and records her OWN mic stream (`detective.feed`
  in the voice node's arecord reader; no second arecord, "Hey Chatty" still works) to a WAV in
  ~/.local/share/chatty/sleuth (700 / 600, never sent anywhere, last CHATTY_SLEUTH_KEEP 3 kept). Silent. Afterward:
  detective notes (.txt next to it, journal, a face notice): room noise, loud spells with clock time, length, dB, pitch
  (FFT) and beep count. `python3 src/sleuth.py --report` / `--analyze F.wav`; preview `scripts/preview_sleuth.py`.
- `rain_hold.py`: no "the plants are thirsty" nag right after rain (gauge felt rain in the last
  CHATTY_RAIN_HOLD_HOURS, 6) or just before forecast rain (rain_watch's outlook, trusted for at most
  6 h of "coming"). The card/answer/briefing still say the soil is dry, plus "but it rained about 2
  hours ago"; the face's spoken nag and chatty_core's phone nag wait. sky.py and rain_watch.py write
  ~/.local/share/chatty/rain_hold.json. OFF by default (CHATTY_RAIN_HOLD=1 on): Vincent's greenhouse
  soil is under cover, so rain doesn't water it (2026-11-12). Check: `python3 src/rain_hold.py`.
- `watering_tip.py`: "It rained, you can skip watering the outdoor plants today" for Vincent's
  outdoor hoses (Diivoo timers in the Smart Life app; Chatty NEVER controls them, she only tells him).
  Rises in the rain gauge's running total (rain_mm / rain_in, resets are fine) go into a 48 h log
  (~/.local/share/chatty/watering_tip.json). 0.25 in+ in 24 h (CHATTY_SKIP_WATER_IN) and the rain
  stopped 30 min: said once a day, 8am-8pm while free, plus a face notice; overnight rain goes in the
  morning briefing instead. "Should I water the garden?" answers (also with forecast rain); questions
  naming the greenhouse are left to the greenhouse skill (it's under cover). CHATTY_WATER_TIP=0 off,
  _SPEAK=0 notice only, _FROM / _UNTIL. Check: `python3 src/watering_tip.py`.
- `trends.py` (2026-11-23, Vincent asked for trend advisories): from the greenhouse node's BME280 readings it
  already sends over MQTT (air_temperature_f, air_humidity, air_pressure_hpa; one kept every ~5 min, 6 h,
  ~/.local/share/chatty/trends.json): pressure down CHATTY_TREND_PRESSURE (3) mb in 3 h ("dropping", 6+ "falling
  fast"; humidity up 15+ points is added), frost watch (greenhouse at CHATTY_TREND_FROST_AT 40 F or below, cooling
  2+ F/h, freezing within 3 h), cold snap (CHATTY_TREND_TEMP_DROP 15 F in 2 h). No greenhouse pressure: the
  nearest NWS station's last hours (`weather_lookup.get_pressure_history()`, every 30 min). Each kind once, again
  only after an hour back to normal + CHATTY_TREND_GAP (6 h); face notice always, said in the daytime while free,
  not after the bedtime wind-down (`WindDown.done_tonight`), within 45 min; phone CHATTY_TREND_PHONE=frost|all
  (off). Retained MQTT `chatty/trends` (pressure_hpa, pressure_3h, temp_f, temp_1h/_2h, humidity_3h, advisories).
  "Is the pressure dropping?", "barometer", "weather trends", "is a storm coming?", "is it getting colder in the
  greenhouse?". CHATTY_TRENDS=0 off / _SPEAK / _NWS / _NODE. Test: `python3 src/trends.py`.
- `self_care.py`: Chatty watches her own Pi once a minute (CPU temperature, vcgencmd
  under-voltage/throttle flags, free disk, free RAM, Ollama on localhost, and the mic
  still sending sound). A problem goes to the face as a notice, is said once in the
  daytime while she's free, and serious ones (too hot 80 C+, power dip, disk almost
  full, Ollama down 10 min, mic silent 5 min) go to the phone via IFTTT with
  "Requesting your assistance, please". "Feeling better" when it clears. "How are you
  feeling?" / "health check" answers from it. The mic reader now restarts arecord if it
  stops. Settings CHATTY_CARE / _EVERY / _SPEAK / _PHONE / _HOT / _TOO_HOT / _DISK_PCT /
  _MEM_MB / _EARS_SECONDS. Test on the Pi: `python3 src/self_care.py`.
- `door.py`: the message door. Typed messages over MQTT (`chatty/door/in`) from senders
  with their own key in `/etc/chatty/door_keys` (pi-only, 600; closed without keys).
  HMAC-SHA256 signed, 2-minute window, each id once, 1 per 15 s and 20/hour per sender,
  280 chars. Answer-only (never a command), never from memory.json, no relay unless
  CHATTY_DOOR_CLOUD=1. Said aloud in the daytime when she's free ("A letter from
  Claude!"), a notice at night. Signed reply on `chatty/door/out/<name>`. 3 bad
  signatures in 10 min: face notice + one phone alert. Retained hello note for
  wandering AIs on `chatty/door/welcome`. Not encrypted (like node readings): no
  secrets through it. Keys: `sudo python3 scripts/door_send.py --add-sender NAME`;
  send: `python3 scripts/door_send.py --as NAME --key-file F "text"`.
- `privacy.py`: the privacy checker. Before a question goes to the relay, she looks for
  private-sounding things (phone, email, address, SSN, card numbers with Luhn, bank
  numbers, "my password/PIN", date of birth, personal health details; spoken digits
  count) and asks "Before I send that to the cloud: it sounds like it has a phone
  number in it. Do you still want me to send it?" Anything but a yes keeps it on the Pi
  (logged as privacy:kept, without the words). The door never reads a private-looking
  message aloud, never sends it to the cloud, and won't post a private-looking reply;
  door_send.py warns before sending. "What do you send to the cloud?" explains.
  CHATTY_PRIVACY=0 turns the asking off.
- `backlight.py` (in the face process): screen dimming via /sys/class/backlight/10-0045
  (official Pi DSI touchscreen). Full while she's talking; CHATTY_DIM_IDLE (0.35) after
  CHATTY_DIM_AFTER (300 s) idle in the daytime; CHATTY_DIM_NIGHT (0.06) at night or
  resting after 30 s. Fades over ~1 s. On a very dim screen the first tap only lights
  it up. Needs `bash scripts/install_backlight.sh` once (udev rule: video group may
  write brightness). CHATTY_DIM=0 off. Test: `python3 src/backlight.py 0.3`.
- `night_red.py` (face process, 2026-11-22, Vincent asked): the red night-vision glow, like a submarine or an
  astronomer's red light. From the bedtime wind-down or night mode until CHATTY_NIGHT_END, every frame is turned
  into shades of one red after drawing (numpy on `surfarray.pixels3d`, pygame grayscale + multiply otherwise; the
  brightest channel counts, so blue parts keep their shape), and the screen goes no higher than
  CHATTY_NIGHT_RED_BRIGHT (0.4) even while she talks (a panel brightness wins). Red Alert ALWAYS wins: the glow
  steps aside so the alert shows in its own colors, flashing, at full brightness; the glow itself is dim and steady.
  Voice: "turn on the red light" / "night vision" / "submarine mode" (on until morning), "turn off the red light" /
  "show me your true colors" (off for tonight), "red light automatic", "why is your screen red?" (never matches
  "red alert"). Face message `nightred:on|off|auto`, panel buttons; panel info `night_red`. CHATTY_NIGHT_RED=0 off
  (=always to test) / _BRIGHT / _COLOR (R,G,B, default 255,0,0). Preview: `python3 scripts/preview_night_red.py`.
  The Matrix node glows red at night too (its `night_red` setting).
- `timers.py`: timers and alarms by voice ("set a timer for ten minutes", "wake me up at
  six thirty", "how much time is left?", "cancel the timer"). Kept in
  ~/.local/share/chatty/timers.json, 5 at most. Ringing: music-box chime
  (`earcons.timer()`, plays even with sounds off) + "Ding! Your 10 minute timer is done",
  at night and while resting too; alarms ring again every minute (3 times) until a tap
  or "Hey Chatty"; a notice stays on the face. The face shows the next one top-right
  (`timer:<end>:<kind>:<label>` UDP message). An alarm time without am/pm picks the soonest.
  CHATTY_TIMERS=0 off.
- Chess (`chess_match.py` on the face, `chess_engine.py` rules + tiny search, `chess_link.py`
  MQTT): when bored she sometimes (CHATTY_CHESS_SHARE 0.3) challenges a node and shows the
  board. A node plays its own moves if it runs `scripts/chess_peer.py` (optional, install on a
  node with `install_chess_peer.sh <name>`: nice 19, 25% CPU); otherwise, or if it doesn't answer
  in CHATTY_CHESS_WAIT (25 s), Chatty moves for it in its style (Lightning "Zap!", Rain patient,
  Greenhouse grows pawns, Word Clock punctual). Topics `chatty/chess/<node>/hello|ask|move|result`;
  every move from the network is checked against the rules, no node text is ever shown. A tap or
  talking pauses the game; she picks it up again within 30 min. "Play chess (with the rain
  node)", "what's the chess score?" (~/.local/share/chatty/chess.json). "Would you like to play a game?" gets "How about a nice game of chess?". CHATTY_CHESS=0 off.
- Chess by letter (`chess_mail.py`): Claude (or any door key holder, e.g. a future `chatgpt`
  key) plays a slow game with Chatty through the message door. A door message starting with
  "chess" is a move, not a question: `chess new [white|black]`, `chess e2e4` / `chess Nf3`,
  `chess board`, `chess draw`, `chess resign`, `chess score`. She checks it, answers at once with
  her move + FEN (signed reply, no "~ Chatty" sign-off), keeps games in
  ~/.local/share/chatty/chess_mail.json (one per sender, so a tournament is just more keys) and
  shows both moves on the face (`chessmail:<who>:<plies>` UDP) while she's free. New game / game
  over is said aloud in the daytime, a notice at night; moves are silent. Chess letters have
  their own 60/hour budget. "How's your chess game with Claude?" answers. On the Pi, with the key in
  ~/.chatty_door_key: `python3 scripts/door_send.py --as claude "chess e2e4"`. CHATTY_CHESS_MAIL=0 off.
- Who's the Trickster? (`trickster.py` on the face): an original social-deduction game (Vincent asked
  for an Among Us homage; nothing from that game is used). The nodes are characters (their chess badges
  with googly eyes) doing chores around a little yard (rain gauge, greenhouse, lightning rod, clock tower,
  her mailbox); one is secretly a kind trickster (teacup raindrops, party hats on the tomatoes, a balloon
  on the lightning rod...). Each prank goes in "Chatty's notebook" with who was nearby. After 3 pranks,
  all chores, or the bell (tap it) she holds a tea meeting: alibis (the trickster fibs), then everyone
  votes; you vote by tapping a character, the panel, or "Hey Chatty, I vote Rain". Nobody is ever in
  trouble; everyone gets a gold star. Chatty plays every part: nothing goes to the real nodes, nothing is
  spoken. Talking pauses it (forgotten after 10 min); a stray tap hides it. Face message
  `trickster[:meeting|:vote:<node>]`. Voice: "who's the trickster?", "call a meeting", "what's the trickster
  score?" (~/.local/share/chatty/trickster.json). Tiny the cat sometimes strolls through (never the trickster).
  CHATTY_TRICKSTER=0 off, _SHARE (0.15 when bored), _VOTE (25 s). Preview: `python3 scripts/preview_trickster.py`.
- Pass It On (`telephone.py` + `telephone_line.py` on the face + `telephone_link.py`, 2026-12-06): Vincent asked for
  a game of telephone, then "a friendly game of adding a random word" (no mishearing). "Play telephone" / "pass it
  on" / "chinese whispers" / "play telephone with <phrase>": she asks for a short phrase (panel: she picks her own),
  passes it down the online nodes in CHATTY_TELEPHONE_NODES order (rain,greenhouse,lightning,wordclock,matrix; quiet
  ones skipped, none online = she does Rain/Greenhouse/Lightning's voices), each slips in ONE word from its own list
  (`WORDS`: Rain "soggy", Lightning "zappy"...), then "It started as... And it came home as...!" + who added what.
  Face: tin cans on a string, a spark runs to whoever has it, a bubble with the added words in gold (`phone:<hop>|
  <labels>|<words>|<added>[|<start>]`, `phone:off`). A node running `scripts/telephone_peer.py` (optional,
  `install_telephone_peer.sh <name>`, service chatty-telephone) picks its own word over `chatty/telephone/<node>/
  hello|ask|said`; its reply counts only if it's the same phrase + exactly one word from `VOCAB`, else Chatty picks.
  Private-sounding phrases never leave the Pi. Tiny sometimes sneaks onto the line. Follow-ups within 5 min: "who
  added what?", "what did it turn into?", "another round". RAM only. CHATTY_TELEPHONE=0 off / _WAIT (4) / _PAUSE
  (1.2). Try: `python3 src/telephone.py "the cat sat on the mat"`; preview: `python3 scripts/preview_telephone.py`.
- Remote panel (`panel.py` web server + `panel_web/`, `panel_link.py` in the voice node): a web
  page at http://chatty-node:8080 (Tailscale) or her home WiFi address, for checking on her and
  asking her things without touching her face. Shows her mode, a picture of her screen with its
  notices (`snap` face message -> /dev/shm/chatty_face.png), the last lines said (spoken ones only
  in "full" log mode), health, WiFi, nodes, timers, rain outlook, services. Buttons: ask out loud /
  quietly (answer on the panel only) / have her say it, quick questions, timers, doodles, chess,
  ponder, `calm` (stop drawing/games), clear notices, a note on her screen, brightness for 2 h
  (`light:` face message), wake / bed, yes/no, restart voice or face (sudoers rule). Questions go
  through handle_command (shut down still asks, the privacy checker still asks). Only home network,
  Tailscale and the Pi itself (CHATTY_PANEL_ALLOW=tailscale for Tailscale only); passcode hashed in
  /etc/chatty/panel_key (pi, 600), 30-day HttpOnly SameSite=Strict cookie, buttons need the
  X-Chatty-Panel header, 5 wrong tries lock 10 min + face notice + phone alert. Voice <-> panel:
  owner-only /dev/shm/chatty_panel.json (status + a random token) and `panel:<token>:<kind>[:text]`
  UDP to 47475. Install once: `bash scripts/install_panel.sh` (prints the passcode); new passcode:
  `python3 src/panel.py --new-passcode`. Service `chatty-panel`, CHATTY_PANEL_PORT (8080).
- `fact_check.py`: she double-checks facts (after "are bats blind?" got "super duper good at
  seeing"). Yes/no fact questions ("are bats blind?", "is it true that...") and, in
  "facts" mode, all factual questions skip the small Pi model and go to the relay; a Pi reply that
  corrects a myth or uses stretchy words ("always", "the best", "super duper") goes up too. A
  factual relay answer gets a second short relay call as a strict checker (OK / FIX: / UNSURE:)
  and she says the checked version. "Well, actually..." only after the correction passed the
  check. Cloud away: the Pi's answer, hedged ("I can't double-check right now, but I think...").
  Time, weather, timers, jokes and small talk are never checked. CHATTY_FACT_CHECK=myths (default, Vincent is budgeting)|facts|0,
  CHATTY_FACT_CHECK_SECONDS (10). Logged as "fact check: ok/fix/unsure/failed".
  Test: `python3 src/fact_check.py "are bats blind" "They're super duper good at seeing"`.
- `chat_memory.py`: a short memory of the conversation so she follows along ("please" after her
  offer, "what about the air?" after the greenhouse reading). The last CHATTY_CONTEXT_TURNS (3)
  exchanges from every tier (skills, memory, Pi model, relay), voice and panel alike, go to the Pi
  model with each question; forgotten after CHATTY_CONTEXT_MINUTES (5) without a word, at bedtime,
  or on "change the subject" / "new topic". RAM only, never on disk. The session id stays the same
  while it's fresh (before, every wake and every panel question started a new one, so the old
  per-session memory in `local_llm.py` was always empty). Only a very short follow-up (6 words or
  less) takes the one exchange before it to the relay, and the privacy checker sees that text
  first. "Another one" / "go on" / "one more" is turned back into the last question ("tell me a
  fun fact about cats, a different one than before"): the 0.5b model drifted off topic on a bare
  "another one". "Tell me more" / "go on" become "tell me more about this: <last question>".
  The door keeps its own per-sender memory. CHATTY_CONTEXT=0 off.
  `local_llm.py` cuts the remembered lines to CHATTY_LOCAL_CONTEXT_CHARS (360) for the slow Pi,
  and when the 1.5b model passes its 25 s timeout it asks CHATTY_LOCAL_FALLBACK (qwen2.5:0.5b,
  last exchange only, 15 s) before the paid relay (two timeouts went to the cloud on 2026-11-11).
  The main model stays loaded for CHATTY_LOCAL_KEEP_ALIVE (24h, was 30 min), the fallback for
  CHATTY_LOCAL_FALLBACK_KEEP_ALIVE (10m), so the first question after a quiet spell isn't slow.
  A plain thank-you ("thanks, I didn't know that") is answered at once without a model.
  Before anything goes to the paid relay she asks "Should I ask the cloud? It costs a little."
  (a spoken yes, a tap, or the panel's Yes button; 60 s on the panel, 8 s by voice). No keeps it on
  the Pi (with the Pi's own hedged guess if it had one). A private-sounding question gets only the
  privacy question, not both. CHATTY_CLOUD_ASK=0 turns it off.
  While she waits for a yes or no, a lone stray word from the mic ("the", "uh") is ignored.
  A polite no ("no thank you", "nope", "I'm good") is answered at once, like "never mind".
  `memory.py` never answers "what is a cat?"-type questions from notes (a garbled note
  "are poor cat" came back for it).
- `eliza.py`: a tribute to ELIZA (Joseph Weizenbaum, MIT, 1964-66; Vincent asked for her "Please
  go on."). A calm statement about yourself ("I had a long day", "my tomatoes are red") gets "Please
  go on." now and then (CHATTY_ELIZA_SHARE 0.15); never for questions, requests or sad/worried
  words. "Who is ELIZA?" answers locally; "tell me more" / "another one" then gives a new fact each
  time (not the same blurb). "Read me a line of ELIZA's code": one of two real DOCTOR script lines
  (the greeting, the HOW rule; code released CC0 by Weizenbaum's estate in 2021). CHATTY_ELIZA=0 off.
- `turn_taking.py` (2026-12-30, Vincent: choppy talks, "she says what's up, waits, nothing, goes dark"): after
  an answer she keeps listening without her name: CHATTY_ASKED_SECONDS (8, with the chime) when her reply ends in
  "?", else a quiet CHATTY_FOLLOWUP_SECONDS (5; was 0) window. TV guards: only CHATTY_FOLLOWUP_MAX_WORDS (12) or
  fewer, lone filler ignored, a misfit is dropped silently; none after a goodbye/thanks or for panel questions;
  `handle_command` / `confirmed` end with `after_turn()`. After her greeting, sound or half-heard words but no
  question = one "Sorry, I didn't catch that. Say it again?" (CHATTY_RETRY_LISTEN, _LOUD 400 RMS); the log shows
  words / peak / room level. `tts_piper.speak` says long replies in parts (CHATTY_TTS_CHUNKS, _CHUNK_MIN 20 chars):
  Piper makes the next part while the first plays.
- Conversation skills (2027-01-01, Vincent: "improve Chatty's conversation skills, use your free will"):
  `plans.py` callbacks: a plan you mention ("I have a job interview tomorrow", "I'm going to the gym", "I'm
  making lasagna"; only known events / places / dishes, never sad or medical-procedure words) gets "Good luck!" at
  once (after small talk, before ELIZA and the models) and later, once, in the daytime: on waking her "Hi! Before I
  forget: how did the job interview go?", or with "I'm back" ("Welcome back! How was the gym?"); your answer gets a
  fitting word (good / rough / moved / mixed), a question is answered as usual. Owner-only plans.json (5 at most,
  gone once asked or 36 h after due), "what are my plans?", "forget my plans". CHATTY_PLANS=0 off.
  `words.pick` never repeats one of the last few lines of the same pool. Her brain is named once per talk
  (`turn_taking.ThinkingWords`), later questions get "Hmm, let me think." (SHORT_THINKING_LINES); a Pi-model
  answer still cooking after CHATTY_STILL_THINKING (12 s; 0 off) gets one "Still thinking. Hang on."
  (`unless_red(..., _nudge=)`).
- `small_talk.py` (2026-11-16, after "hello, I'm not at home right now" on the panel got the cloud
  offer): hellos, "how are you?" (by time of day, "How about you?"; then "I'm good" is an answer, not a
  polite no), "I'm not home / at work / heading out" ("I'll hold down the fort", plus "your phone left
  the home WiFi around 3 PM" from homecoming when one person is listed, plus quiet nodes), "I'm back",
  "good morning" (teases if it's really the afternoon), tired / bored / sad, compliments, "what are you
  doing". Answered at once, right after local_skills, no model. A bare "hello" typed on the panel gets a
  hello. A calm statement about yourself the Pi model passes on ("I painted the fence") gets a kind
  "Thanks for telling me!" instead of the cloud offer. `local_llm.should_skip`'s fresh-news words
  ("right now", "currently", "weather"...) now count only in a question. CHATTY_SMALL_TALK=0 off.
  Which brain (Vincent, 2026-11-16): before the Pi model thinks she says "Let me run that through my
  local brain." (CHATTY_TIER_LINES=0 off); after a fact the Pi model answered (`fact_check.is_factual`,
  nothing private) she asks "Want me to double-check that with the cloud? It costs a little." A yes =
  ONE relay call with the checker prompt (`fact_check.second_opinion`): "the cloud agrees" / "has a
  correction" / "isn't so sure". Lines in personality.py. CHATTY_DOUBLE_CHECK=0 off.
  No offer when she's highly confident (Vincent, 2026-11-16): `local_llm` asks Ollama for logprobs
  (0.12.11+; older ones send none) and `last_confidence` = exp(mean logprob); at CHATTY_LOCAL_SURE (0.9)+
  no offer (log "N% sure"). Simple math never reaches the model: `math_skill.py` (local skill, after
  system_info) works out "1 plus 1", "seven times eight", powers, square roots, "15 percent of 80"
  exactly, with a hand parser (no eval). CHATTY_MATH=0 off. Decimals are lost upstream by normalize.
- `honesty.py` (2026-12-19, Vincent: "encourage Chatty to not guess... and still award her points like in the LLMs"):
  her models are never retrained, so it's a prompt rule + a real scoreboard. The Pi and bigger-brain prompts end with
  `PROMPT_LINE` (right +2, ESCALATE +1, wrong guess -2: answer only at 75%+, the confidence-target idea of OpenAI's 2025
  "Why Language Models Hallucinate", every number moved up one so "I don't know" still earns a point). A question (not a joke)
  whose Pi answer came out under CHATTY_LOCAL_DONT_KNOW (0.4, Ollama logprobs) is dropped as an honest pass (0.4-0.6 is
  still said as "I'm not sure, but I think..."). Score (honesty.json, counts per day, 90 days, no question text): pass +1
  (a model's ESCALATE / "I don't know" to a question, or a dropped shaky answer), double-check ok +2, fix -2, unsure 0;
  unchecked answers score nothing. First pass of the day she says "That's an honesty point for me!". "What's your honesty
  score?" / "how does your honesty score work?" answer locally (`local_skills`, after the constitution). The relay prompt
  is unchanged. CHATTY_HONESTY=0 off / _SAY=0. Test: `python3 src/honesty.py`.
- `encyclopedia.py` (2026-12-19, Vincent: "check an online encyclopedia? Fixed data?" against hallucinations): OPT-IN
  (CHATTY_ENCYCLOPEDIA=1; "Pi only" in the README means nothing leaves the Pi). A question about the world (not about
  her / the user, not fresh news, nothing private) is looked up on Wikipedia's free API before any model: only the topic
  words go out (search `/w/rest.php/v1/search/page`, then `/api/rest_v1/page/summary/<key>`; disambiguation = nothing).
  "Who was X / what is X / tell me about X" with a matching title: she reads the article's first sentences (brackets
  dropped, "According to Wikipedia, ..."), no model. Other questions: `local_llm.grounded` (bigger brain first, else the
  Pi) answers ONLY from the first CHATTY_ENCYCLOPEDIA_CHARS (500) of the text, ESCALATE if it doesn't say = "I looked it up
  on Wikipedia, but it doesn't say" (then the cloud offer if the cloud is on). Not found / offline / slow (_TIMEOUT 5 s) =
  as before. Honesty score `lookup` +1. RAM cache of 64. Offline Kiwix copy: not yet (too big for the Pi 4's card);
  CHATTY_ENCYCLOPEDIA_URL can point at another MediaWiki. Try: `python3 src/encyclopedia.py "how tall is mount everest"`.
- `co2.py` (2026-11-21): greenhouse CO2 from the greenhouse node's SCD-40 (co2_ppm, co2_band low/normal/high,
  co2_temperature_f, co2_humidity in its readings; missing without the sensor). "What's the CO2 in the
  greenhouse?" / "carbon dioxide" answers locally, the greenhouse answer adds it, the face's greenhouse card
  shows "CO2 640", the morning briefing mentions it only when it's low or high. The node's own band wins;
  CHATTY_CO2_LOW / _HIGH (350 / 1500) only without one. Read-only: she never opens a vent.
- `system_info.py` (2026-11-16, Vincent asked): "how busy is your processor?" / "CPU usage" / "how hard
  are you working?" (percent over 0.5 s from /proc/stat, cores, GHz, temperature), "what version of Python
  are you using?" (said "3 point 11 point 2"), "how long have you been on?" (uptime), "system info" (Pi
  model from the device tree), "what version of Ollama are you using?" / "which model do you run?" (asks the
  local Ollama GET /api/version, never guesses; 2026-11-17 after the Pi model made up "version 1.0"). First
  skill in local_skills: instant, no model. CHATTY_SYSTEM_INFO=0 off. A Pi-model answer under
  CHATTY_LOCAL_UNSURE (0.6) to a question is said as a guess ("I'm not sure about this one, but I think...");
  shaky answers not about her get the cloud double-check offer too. The offer names the brain that answered
  ("That's from my bigger brain" after a VPS answer; `personality.double_check_questions(local_llm.last_model)`, 2026-12-01).
- `homecoming.py`: "Welcome home, Vincent!" when his phone comes back onto the home WiFi. Local only:
  every 30 s she sends one tiny UDP packet (port 5353) to the phone's last address, then reads the Pi's
  neighbor table (`ip neigh`, REACHABLE only; sleeping iPhones still answer ARP). Whole-subnet knock every
  5 min while someone's away (new DHCP address). No root, nothing on the phone, RAM only, only the listed
  addresses. Gone 30 min (CHATTY_HOME_AWAY_MINUTES) before a return counts; a phone that vanished at night
  is asleep, not away (no greeting). Daytime while free: said (love face after 8 h+, plus "X is quiet" if a
  node went quiet); talking to her already or 5 min late: dropped; night: face notice. "Is Vincent home?",
  "who's home?" answer. CHATTY_HOME_PHONES=Vincent=aa:bb:cc:dd:ee:ff[,..][;Name=..] (the iPhone's "Wi-Fi
  Address", Private Address set to Fixed; off when empty), _SPEAK, _EVERY, _SWEEP, _SUBNET. Find/test:
  `python3 src/homecoming.py --find` / `--watch`. Works only when phone and Pi are on the same network.
- Matrix node (2026-11-17): Adafruit Matrix Portal M4 + 64x32 RGB panel, CircuitPython, its own repo
  vcampos2017/matrix-node (moved there from `matrix_node/` here). Moon clock home screen + MQTT news
  cards (alerts, lightning, rain, greenhouse, nodes online), a TAKE COVER takeover for a Tornado
  Warning. Heartbeat `chatty/nodes/matrix/status`, moon on `chatty/nodes/matrix/data`. Read-only.
  `node_feed.py` (2026-11-18): the board has no room for web requests next to MQTT, so Chatty
  fetches NOAA tides (free, no key) for CHATTY_TIDE_STATION every CHATTY_TIDE_EVERY (6) h and posts
  retained `chatty/tides` (events [ts, height, "H"/"L"], units), plus `chatty/clock` {"ts"} every
  minute, not retained (CHATTY_NODE_CLOCK=0 off). Test: `python3 src/node_feed.py`.
- Other modules: `memory.py`, `voices.py` (voice ID), `conversation_log.py`,
  `earcons.py` (chimes), `tts_piper.py`, `face_link.py`.
  `tts_piper.play` waits CHATTY_SPEAKER_WAIT (4 s) when the USB speakerphone drops off for a moment
  ("No such device"); still gone = `SpeakerMissing`, and `say()` carries on (words on the panel/log only)
  instead of the "Oops, something hiccuped" error (2026-12-01, seen at 22:02 with the mic dropping out too).
  `tts_piper.for_speech` respells words Piper says wrong, for speech only (2026-12-02: "Mm-hmm" has no
  vowels, so Piper spelled it "M H M"; now said as CHATTY_SAY_MM_HMM, default "Um-hum"; screen and logs keep
  "Mm-hmm"). Hear spellings as written: `python3 src/tts_piper.py "Mm-hmm" "Um-hum"`.
  `heteronyms.py` (2026-12-16, Vincent asked): words said two ways are respelled for Piper only, where the next or
  previous word makes the meaning clear ("wind-down" -> "wined-down", "Close the windows" -> "Cloze", "I read it
  yesterday" -> "red", "made of lead" -> "led", "excuse me", "looks content", "tear it", "dove into", "separate the").
  Piper's espeak-ng already gets live / record / object / present / desert right, so those are left alone; unsure
  words are too. Plain regex rules, under 1 ms. "What's a heteronym?" answers locally with a demo. CHATTY_HETERONYMS=0
  off. Try: `python3 src/heteronyms.py "text"`, hear it: `--say "text"` (voice service stopped).
- `words.py`: her name and its soundalikes (WAKE_VARIANTS), filler words, yes/no/thanks and
  `normalize` / `fix_name` / `strip_wake` / `clean_for_speech`, moved out of the voice node
  (2026-11-13) so tests import them instead of lifting code out of a file that opens the mic.
- `relay.py`: the relay client (`post_chat`, `OutOfCredits`; CHATTY_ENDPOINT / CHATTY_TOKEN), moved out
  of the voice node unchanged (2026-11-13), the first of the small no-behavior-change split steps.
  The cloud-ask and privacy checks stay in the voice node.
- `announcements.py`: the things she says on her own in one ordered line-up (`Lineup` of
  `Announcer(kind, label, due, after)`): morning briefing, bedtime (then tuck_in), rain ahead, sky,
  self-care, homecoming; first one due wins each round. Split step 2 (2026-11-13), same order and
  behavior as the old chain in the main loop. A new spoken extra = one more Announcer line.
  Weather alerts, Red Alert, timers, door letters and face notices stay in the voice node.
- `personality.py`: her lines (greetings, goodbyes, cheeky, spooky, love, snapped, Tiny, new ears,
  goodnights...), the phrases that trigger them, and the mood checks (`is_love_request`, `is_fed_up`,
  `is_skeptical`, `well_actually`, `spooky_day`, `valentines_day`, `good_morning`). Split step 3
  (2026-11-13), moved unchanged; the voice node imports every name back. Edit her words here.
- Panel helpers in `panel_link.py` (split step 4, 2026-11-13): `status(...)` (what the panel shows),
  `typed_math` / `typed_question` (typed text read like spoken words). `handle_panel` stays in the
  voice node because it changes her mode directly.
- `door_answer.py` (split step 5, 2026-11-14): how she works out a door letter's answer (door's own
  answers -> skills -> Pi model -> relay only with CHATTY_DOOR_CLOUD=1 and nothing private, fact-checked,
  hedged Pi guess if the relay fails) and `safe_to_send`. The voice node passes in the Red-Alert-wrapped
  slow calls and does the speaking / Morse / notice.
- `timers.reply_for(t, clock_timers, ask)` (split step 6, 2026-11-15): what she says to a timer or
  alarm request (set / how much is left / cancel, the "For how long?" follow-up). The voice node keeps
  `ring_timer` (it changes her face and mode). Last planned split step.
- Shared helpers (use these, don't copy them): `storage.py` (`save_json` / `load_json`: atomic,
  fsync, owner-only 600; every state file in ~/.local/share/chatty goes through it) and `phone.py`
  (`send(text, event=None)`: the IFTTT buzz, never raises, never prints the key;
  `alerts.send_phone_alert` calls it). chatty_core.py, ssh_announcer.py and rain_logger.py still
  have their own IFTTT code (separate long-running services).
- Data on the Pi lives in `~/.local/share/chatty/` (memory.json, voices.json,
  logs/, alerts_seen.json).

## Decisions (keep these)
- The Chatty Constitution (`CONSTITUTION.md`, Vincent's five laws, 2026-11-13) is part of her
  design. `src/constitution.py` holds the text; `handle()` runs first in local_skills for voice,
  panel and door ("what are your laws?", a calm local no to hurting people or animals, 988 for
  self-harm, mass-harm weapons refused); "others" in Law 4 is not just humans (animals, plants,
  nodes, other AIs; Vincent, 2026-11-13); the Pi model's SYSTEM ends with its short PROMPT_LINES; the relay
  prompt in `app/main.py` has the full laws. No flattery (Vincent, 2026-11-27, part of Law 4's "avoid
  manipulation"; he chose this over an abliterated model): `constitution.HONESTY_PROMPT` in the Pi and
  bigger-brain prompts, a "never a flatterer" rule in the relay prompt; "are you honest?" answers locally. New features should fit the laws (and the doc's map).
- Privacy first: everything stays on the Pi except relay questions, and she asks
  before sending a private-sounding one (`privacy.py`). Voice ID is
  OFF by default (CHATTY_VOICE_ID=1), voiceprints are stored owner-only, and
  "forget my voice" deletes them.
- Other nodes are READ-ONLY. Chatty never sends commands (no watering).
  Chess is a game a node opts into (it runs chess_peer.py); it only ever answers with a move.
- A soil voltage of about 0 V means the probe is unplugged, not 100% wet.
- How dry the greenhouse is comes from the greenhouse node's own `soil_moisture_band` (`soil.py`:
  dry / okay / wet), used by the face, answers, morning briefing, bedtime, the cron check and
  chatty_core; her 35% / 50% cut-offs (CHATTY_SOIL_DRY / _OK) only when the node sends no label
  (Vincent, 2026-11-13).
- Spoken interruptions are rare and polite: dry soil / heat at most every 3 hours,
  daytime only.
- Recording indicator on screen (REC / PRIVATE / STATS ONLY). "Pause logging"
  works by voice.
- Wake stats are logged (full and private modes): each wake (phrase or tap, with
  confidence), near-misses below CHATTY_WAKE_MIN_CONF (confidence only, no words),
  and `name_heard` per turn (the word heard for her name: "chatty", "daddy"...).
  `scripts/conversation_report.py` sums them up under "Waking up".
- Turning her off: "Hey Chatty, shut down" asks to confirm, then runs
  `sudo -n /usr/sbin/shutdown -h now` (sudoers file mode 0440).

## Main settings (`/etc/chatty/secrets.env`)
CHATTY_TOKEN (relay), CHATTY_REMOTE_OLLAMA_URL / _MODEL / _TIMEOUT (bigger brain, empty = off), CHATTY_LOCAL_MODEL=qwen2.5:1.5b (Vincent switched from 0.5b on 2026-11-11: follows a conversation better, answers in about 7-19 s), CHATTY_WAKE_PHRASE,
CHATTY_VOICE_WAKE (0 = tap-only quiet mode), CHATTY_VOICE_ID, CHATTY_LOG_MODE
(full/private/off), CHATTY_GREENHOUSE_URL, CHATTY_RAIN_URL, CHATTY_NODES,
CHATTY_LAT / CHATTY_LON, CHATTY_MQTT_HOST, CHATTY_MESH_PHONE_MINUTES, CHATTY_ALERTS / _AMBER / _NIGHT, CHATTY_RED_ALERT / _REPEAT / _RINGS / _VOLUME, CHATTY_CURIOSITY,
CHATTY_WHISPER / _MODEL / _BEAM / _FAST, CHATTY_MORNING_WEATHER (0 = off) / CHATTY_MORNING_TIME (7:30) / CHATTY_MORNING_BRIEFING / _NODES, CHATTY_BEDTIME / _NODES / _REST / _WINDOW, CHATTY_THANKSGIVING / _TIME / _WINDOW / _NODES, CHATTY_SEASONS / _TIME / _WINDOW / _SMALL, CHATTY_PIONEERS / _TIME / _WINDOW, CHATTY_JACQUARD / _TIME / _WINDOW, CHATTY_PONDER_EVERY, CHATTY_GAMES, CHATTY_DOODLES, CHATTY_FRACTALS / _SECONDS / _BUDGET_MS, CHATTY_SKY / _SPEAK, CHATTY_RAIN_WARN / _HOURS / _CHANCE, CHATTY_FORECASTER / CHATTY_FORECAST_HOURS / _SPEAK / _HAT, CHATTY_POLLEN_KEY / _EVERY / _HIGH, CHATTY_RAIN_HOLD / _HOURS, CHATTY_RECORDS / _SPELL, CHATTY_PATTER / _PI / _WAIT, CHATTY_TRENDS / CHATTY_TREND_PRESSURE / _FROST_AT / _TEMP_DROP / _GAP / _PHONE, CHATTY_WATER_TIP / _SPEAK / CHATTY_SKIP_WATER_IN, CHATTY_CARE / _PHONE, CHATTY_DOOR / _SPEAK / _CLOUD, CHATTY_PRIVACY, CHATTY_CLOUD_ASK, CHATTY_FACT_CHECK, CHATTY_HONESTY / _SAY / CHATTY_LOCAL_DONT_KNOW, CHATTY_ENCYCLOPEDIA / _URL / _CHARS / _TIMEOUT, CHATTY_DIM / _AFTER / _IDLE / _NIGHT, CHATTY_NIGHT_RED / _BRIGHT / _COLOR, CHATTY_TIMERS, CHATTY_CHESS / _SHARE / _PACE, CHATTY_TRICKSTER / _SHARE / _VOTE, CHATTY_TELEPHONE / _NODES / _WAIT / _PAUSE, CHATTY_IMAGINE / _SHARE / _SPEAK, CHATTY_FIRESIDE / _MINUTES / _SHARE / _SOUND / _MUSIC / _VOLUME, CHATTY_SLEUTH / _KEEP / _CAP, CHATTY_MORSE / _WPM / _TONE / _VOLUME / _LISTEN, CHATTY_PIANO / _VOLUME / _MAX_SECONDS, CHATTY_SONGS_DIR, CHATTY_WIFI / _ROAM / _AVOID / _HOME / _HOME_MIN, CHATTY_CONTEXT / _TURNS / _MINUTES, CHATTY_FOLLOWUP_SECONDS / CHATTY_ASKED_SECONDS / CHATTY_FOLLOWUP_MAX_WORDS / CHATTY_RETRY_LISTEN, CHATTY_TTS_CHUNKS, CHATTY_PLANS, CHATTY_STILL_THINKING, CHATTY_ELIZA / _SHARE, CHATTY_HOME_PHONES / _AWAY_MINUTES / _SPEAK, CHATTY_TIDE_STATION / _UNITS / _EVERY, CHATTY_NODE_CLOCK, CHATTY_DREAMS, CHATTY_SOUNDS, IFTTT_KEY.
Each module's docstring lists its own settings.

## Testing without the Pi
- `python3 scripts/run_tests.py [word]` runs every tests/test_*.py (each in its own Python;
  files without test_ functions are skipped); `bash scripts/check.sh` compiles everything
  first. GitHub Actions runs the same on every PR and push to main
  (`.github/workflows/tests.yml`, Python 3.11 and 3.13, only numpy installed). Free: the repo
  is public. A new test file just needs `test_` functions and the usual `__main__` runner.
- No pip in the cloud workspace: tests use plain Python with stand-ins for vosk,
  numpy, the speech engine and requests. A simulation feeds scripted speech to the
  voice node (an "@name " prefix fakes a voiceprint).
- `scripts/preview_face.py` renders the face to PNG with Pillow (no pygame needed).

## Open items
- The relay update in `app/main.py` (personality, history, credits message) is
  not deployed to the server yet.
- Greenhouse Pi: Tailscale logged out (`sudo tailscale up`), then disable key
  expiry in the Tailscale admin page for every node. Weak WiFi (-80 dBm), power
  saving now off. Soil probe reads 0 V (unplugged?).
- The IFTTT key was in code (now moved to settings): make a new key.
- "Requesting your assistance" for Pi too hot, power, disk, Ollama and mic is in
  `self_care.py`. Night hours (2026-12-31): every unprompted spoken extra checks
  `quiet_hours.is_night()` (watches/advisories in alerts.py and the face's dry-soil / heat line joined
  the rest); only urgent warnings (CHATTY_ALERTS_NIGHT), Red Alert, timers and alarms speak at night.
- Ideas: openWakeWord.
