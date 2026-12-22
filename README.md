# Cat Working the Night Shift

Entry for the Make Fun bounty **"One Image: A Cat Working the Night Shift
at a Convenience Store"** (`u-gemsen-one-image-a-cat-working-the-night-shift-at-a-025e94c5`).

- Reward pool: $2.00 across the top 10 places (paidPlaces 10), entry fee $0.
- Deadline: 23 Dec 2026, 07:05 WIB.
- Entry: one square 1024x1024 picture. A huge tired tabby cashier in a
  tiny teal uniform and cap props its cheek on one paw and scans a tuna
  can with the other, deadpan, while a sleepy mouse customer pays with a
  coin bigger than its head. The wall clock says 3:00, the neon OPEN sign
  glows, snack shelves and under-counter drink fridges fill the store.

## How to run

Python 3, standard library only (no PIL):

```sh
python3 main.py            # writes /output/entry.png
ENTRY_OUT=preview.png python3 main.py   # write somewhere else
```

`main.py` renders the scene at 2x with its own tiny rasterizer
(spans, ellipses, polygons, beziers) and box-downsamples to a
1024x1024 PNG, well under the 1 MiB gate.
