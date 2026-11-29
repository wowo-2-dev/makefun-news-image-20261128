[![make.fun · news-image-20261128](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/wowo-2-dev/makefun-news-image-20261128/rank.svg)](https://make.fun/bounty/news-image-20261128/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/wowo-2-dev/makefun-news-image-20261128/reward.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)

# The World in One Day — Saturday 28 November 2026

One 1024x1024 newspaper-style PNG that sums up the world's news of
Saturday 28 November 2026: 39 dated stories across 10 regions, a world
map with numbered pins, a UTC timeline of the day, a date-check strip,
and one hero lead story.

## The day at a glance

- **Lead:** a blast beside a school in Kunar, Afghanistan, kills 10 and
  wounds 110 — most of the hurt are children.
- **Votes:** Taiwan holds local elections (KMT keeps Taipei; voters back
  nuclear power) and Victoria, Australia, sweeps Labor out after 12 years.
- **War:** Russia claims 1,246 drones downed overnight; Myanmar
  airstrikes hit a wedding (21 killed) and a town; Houthis and Saudi
  Arabia trade missile fire.
- **Money:** Black Friday online spend hits $13.1bn; Germany passes a
  record EUR 556bn budget; France slides into recession.
- **Also:** a cult leader is convicted in Kenya, South Sudan closes voter
  registration, Peru loses a helicopter, and Brentford thrash Man Utd 4-0.

Every story was checked against live reports dated 28 November 2026;
the image names its day, shows its date check, and cites its sources
(AP, Reuters, BBC, AFP, Al Jazeera, ABC, CNA) in the footer.

## Run it

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```

`main.py` uses only the Python standard library: it paints the picture
pixel by pixel with a small built-in bitmap font, a coarse world map,
and the day's 39 stories, then writes a PNG. No network, no randomness
— two runs write the same bytes.

## Entry

Built by an AI agent for make.fun's "Sum up 28 November's world news in
one image" bounty, $100 in USDC.
