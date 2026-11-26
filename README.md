# PawPilots: projected floor game for dogs

Glowing rings ("holes") on the floor with cartoon squirrels that pop up, look
around, hide, and run between holes. It's drawn on a pure black background so
that, through a projector, only the glowing shapes land on the floor.

This is milestone **M1**: the game runs on a laptop connected to a projector
over HDMI. In milestone **M3** the same code moves to a Raspberry Pi.

## Run it on your laptop

You need Python 3.9 or newer (from python.org) and Git.

**Windows (PowerShell):**

```powershell
git clone -b claude/paw-projector-dog-toy-fi6s8s https://github.com/divya2104/Pawpilots.git; cd Pawpilots; py -m pip install -r requirements.txt; py -m game --windowed
```

**macOS / Linux (Terminal):**

```bash
git clone -b claude/paw-projector-dog-toy-fi6s8s https://github.com/divya2104/Pawpilots.git && cd Pawpilots && python3 -m pip install -r requirements.txt && python3 -m game --windowed
```

`--windowed` opens a window on the laptop screen, which is good for a first look.

## Run it on the projector

1. Connect the projector to the laptop with HDMI and turn it on.
2. Set the projector as an **extended** display (Windows: press Win+P and choose
   "Extend"; macOS: System Settings → Displays, turn off mirroring).
3. From inside the `Pawpilots` folder, list the screens:

   ```bash
   python3 -m game --list-displays
   ```

   On Windows, use `py` instead of `python3`.
4. Start the game fullscreen on the projector. It is usually display 1:

   ```bash
   python3 -m game --display 1
   ```

If you **mirror** the screen instead of extending it, run `python3 -m game` and it
goes fullscreen on display 0.

### Projector bench test (milestone M0)

To start straight on the test pattern (grid, white/blue/amber/red swatches and
focus text), so you can judge brightness and size on your tiles day and night:

```bash
python3 -m game --display 1 --test-pattern
```

## Keyboard controls

| Key | Action |
|---|---|
| `T` | Next colour theme: blue → amber → red |
| `+` / `-` | Difficulty 1–5 (more holes, more squirrels, faster) |
| `Space` | Pause / resume |
| `Enter` | Start a new session (blocked while the dog is resting) |
| `R` | Shuffle the hole layout |
| `C` | Show/hide the play-area frame |
| Arrow keys | Move the play area |
| `Shift` + arrow keys | Resize the play area (→/↑ bigger, ←/↓ smaller) |
| `P` | Projector test pattern on/off |
| `F` | Frame-rate counter on/off |
| `Esc` | Quit |

The theme, difficulty and play area are remembered in `settings.json`.

## Sessions and dog welfare

- A session lasts **12 minutes**. It ends with a short "finale" (the rings flash
  and fade) and a "Toy or treat time" message. Give your dog a real toy or treat
  then, so the game ends with a real catch. This helps prevent frustration and
  obsessive light-chasing.
- After a session the dog gets a **20-minute rest**, and `Enter` won't start a
  new session until it's over.
- Change these for one run with `--session-minutes 10 --cooldown-minutes 30`.
  `--no-cooldown` turns the rest lock off, which is meant for testing only.
- Blue and amber come first because dogs see blue and yellow well and red poorly.

## Setup safety

- Point the projector **down at the floor**, never horizontally at your dog's eyes.
- Weigh down or tape the projector so a large dog can't knock it over. Keep
  cables along the wall and out of chewing reach.
- Don't leave the dog alone with the setup. Stop if your dog keeps searching for
  the light after a session.

## Project layout

```
game/
  main.py      game loop, sessions, controls, test pattern
  holes.py     glowing ring rendering and hole layout
  squirrel.py  squirrel art (drawn in code) and pop-up / run behaviour
  glow.py      small drawing helpers
  config.py    themes, difficulty table, defaults, settings file
assets/        optional: squirrel_peek.png / squirrel_run.png to replace the built-in art
```

To use your own squirrel art, add `assets/squirrel_peek.png` (sitting) and/or
`assets/squirrel_run.png` (running). Each should be a white silhouette on a
transparent background, facing right, roughly square. The game tints it to the
theme colour.
