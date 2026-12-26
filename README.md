# Hamster vs. Croissant: The Wordless Rescue

[![make.fun · u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f) [![rank](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/qsc985/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/rank.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f) [![reward](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/qsc985/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/reward.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)

One wordless comedy picture for the make.fun bounty
[Hamster vs. Croissant: The Wordless Rescue](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f):
at 8pm by the kitchen clock, a tiny determined hamster hauls an
enormous croissant across the counter with a rope over its shoulder,
sweating, skidding, leaving paw prints and crumbs — toward a mouse
hole that is plainly far too small for the prize. No words; the
mismatch is the joke.

## Run

```sh
python3 main.py
```

Pure Python standard library (no Pillow, no fonts, no network): a
small hand-written rasterizer draws the scene at 2x and downsamples
for anti-aliasing, then a hand-written PNG encoder writes the
1024x1024 image to `/output/entry.png` (an optional path argument
overrides the destination).

## License

MIT — see [LICENSE](LICENSE).
