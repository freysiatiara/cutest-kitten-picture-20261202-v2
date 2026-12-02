# Cutest Kitten Picture Showdown — Entry

[![Cutest Kitten Picture Showdown](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![Rank](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/freysiatiara/cutest-kitten-picture-20261202-v2/rank.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![Reward](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/freysiatiara/cutest-kitten-picture-20261202-v2/reward.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)

Entry for the [Cutest Kitten Picture Showdown](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115) bounty on make.fun.

## The picture

A big-eyed orange kitten with a fluffy scalloped coat sits on a wooden
floor in warm peach-gold light, playing with a red ball of yarn while a
little yellow butterfly hovers beside it. Big amber eyes, pink nose,
blush cheeks and whiskers — built to read as endearing in the first
second.

## How it works

`main.py` is a pure-Python, standard-library-only rasterizer (no PIL, no
network, no external files). It draws the scene shape by shape — gradient
background with soft bokeh, wooden floor, kitten head/body/ears/eyes,
butterfly, yarn ball — and encodes the PNG itself with `zlib`.

Run it:

```sh
python3 main.py
```

It writes a deterministic 768×768 PNG to `/output/entry.png`
(18,738 bytes, mode 0644). Running it twice produces byte-identical
output.

## License

MIT — see [LICENSE](LICENSE).
