# Half-Harnessed, Fully Asleep: Santa Found Him Like This

[![Competition](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df.svg)](https://make.fun/c/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df)
[![Rank](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df/didinska21/reindeer-1812/rank.svg)](https://make.fun/c/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df)
[![Reward](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df/didinska21/reindeer-1812/reward.svg)](https://make.fun/c/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df)

A wordless 1024x1024 Christmas Eve picture: Santa's reindeer sprawled
fast asleep on a hay pile, one red harness strap buckled across his
belly with gold bells, the other strap trailing loose across the floor
with its buckle open — while the loaded sleigh waits and Santa stands
in the doorway light, hands on hips, having just found him like this.
An awake, annoyed teammate glares over the sleigh; big Zzz, drool, a
glowing red nose, a fallen Santa hat and a steaming cocoa mug sell the
nap, with a moonlit snowy window, garland lights and presents for the
holiday warmth. No text anywhere in the picture.

`main.py` renders the picture to `/output/entry.png` with 100% stdlib
Python: a hand-written rasterizer (ellipses, scanline polygons, thick
paths and curves, 2x supersampling with box downsample) and a
hand-written PNG encoder using only `zlib` and `struct`. No Pillow, no
network, no external assets, fully deterministic — the same bytes come
out on every run.
