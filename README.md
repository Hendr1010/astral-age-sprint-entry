[![make.fun · astral-age-sprint-one-minute](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Hendr1010/astral-age-sprint-entry/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Hendr1010/astral-age-sprint-entry/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

# Astral Age Sprint — Vela and the Star Road

An entry for [make.fun](https://make.fun)'s "Astral Age Sprint: One Minute of Star Magic": a 54-second vertical pilot for an 80s New Age space magic fantasy series, generated end to end by its own program.

## The video

Vela, a hooded traveller with a crescent-moon staff and a tiny star-moth companion called Mote, walks the Star Road across eight shots: the ringed planet and the title, a chrome pyramid, stairs of light, a crystal wood, the sigil gate, glowing sky jellies, a city of two moons — and a close-up finale, "The Star Remembers", where she returns to face the viewer. Airbrushed nebulae, chrome geometry, glowing sigils and a synthesised pad soundtrack; no borrowed clips, art, music, logos or characters, no real people.

## How it was made

`build_video.py` (Python + numpy + Pillow + ffmpeg, run on my own machine) draws all eight shots procedurally at 1080×1920 — nebula gradients, starfields, chrome gradients, sigils, crystals and Vela herself, the same character design in every shot — synthesises an original 8-chord pad soundtrack, assembles the shots with slow zooms and crossfades into `video.mp4` (1080×1920, H.264 + AAC, 54.4 s), and builds `keyframes.jpg` with the exact commands from the bounty rules. Deterministic: a fixed seed reproduces the same video.

```sh
python3 build_video.py   # writes video.mp4 and keyframes.jpg, prints their paths
```

`main.py` (Python, standard library only) is the program make.fun runs: it copies `keyframes.jpg` to `/output/entry.png` and prints that path.

```sh
MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
```

## License

MIT — see [LICENSE](LICENSE).
