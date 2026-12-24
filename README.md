# One wrong edge

Take a long strip of paper with 500 dots on it and roll it up. A program is told only where the dots
are in space. Can it find the flat strip again?

The usual method joins every dot to its nearest neighbours and walks from dot to dot along these
edges. The length of a walk stands for the distance on the paper, and from all these distances it
draws a flat map. That works as long as no edge jumps from one layer of the roll to the next.

How many such edges does it take to ruin the map? One is enough, among 2,900 right ones. I put a
single wrong edge into the graphs of 100 rolls that had good maps before. Not one good map was left,
and the usual method draws the ruined ones without a warning.

This project notices the damage, repairs the graph, and says so when no map can be trusted:

1. **One wrong edge changes the whole map.** A quarter of all pairs of dots now have their way
   through this edge. The distances on the map were 2% off before. Now they are 33% off.
2. **The damage shows without knowing the truth.** The program compares the ways along the edges
   with the distances on the finished map. On 7,500 maps this alarm found 4,052 of the 4,053 bad
   ones, and it also rang for 84 of the 3,447 good ones.
3. **The repair beats the best setting.** On 300 rolls with little noise the usual method gave 230
   good maps, although it got the best of ten settings for each roll. With the repair all 300 are
   good, and their distances are 1% off instead of 4%.
4. **Sometimes the right answer is "no map".** I tried it on 2,625 new data sets. It refused all
   1,050 bowls and tubes, which cannot be laid flat. It trusted 520 maps, and 4 of them were wrong.
5. **My course notebook had been lucky.** Its setting gave a nearly perfect map of its one roll. On
   100 other rolls the same setting gave 19 good maps.

![Animation of the web page: one wrong edge folds the map, the repair makes it flat again](web/demo.gif)

**Try it.** Download the project and open `web/index.html` in a browser. Add one wrong edge, watch
the map fold, and let the program repair it. There is nothing to install, and it loads nothing from
the internet. The page starts with a roll that has no wrong edge. Most rolls do have some: press
"New points".

## How it works

![A roll with one red edge between two layers, its folded usual map, and the flat map after the repair](results/figures/story.png)

**The usual method** is called Isomap (Tenenbaum, de Silva and Langford 2000). Every point is joined
to its nearest neighbours, 8 for example. The shortest way along the edges stands for the distance
on the sheet. Then comes the flat map whose distances are as close to these ways as possible.

**The alarm.** On a good map, ways and distances agree for all pairs of points. The program
calculates 1 − r² between the two, the *misfit*. It is 0 when they agree perfectly. A short cut
makes many ways too short. No flat map has room for such ways, so the misfit jumps.

**The repair.** The program does not search for the wrong edge. It makes 15 graphs, with 8, 12 and
20 neighbours in five versions each:

- the usual graph;
- *both ends must choose*: an edge stays only if each end is among the nearest neighbours of the
  other;
- *plane check*, in three strengths: close to a point, the sheet is nearly flat. An edge that leaves
  this local plane by more than 45, 30 or 20 degrees goes.

**The choice.** A map is trusted if its misfit is at most 0.006, if its graph held together without
extra edges, and if no single edge carries more than 25% of all ways. When a usual graph gives such
a map, nothing is changed. Otherwise the best repaired graph with such a map is taken. When there is
none, the answer is "no map can be trusted".

I chose the two limits on 2,625 data sets that are not used for the results: they trust as many
right maps as possible, with at most 1 wrong one in 200.

None of the parts is new. That one short cut can ruin the map has been known since 2002
(Balasubramanian and Schwartz). The misfit is Tenenbaum's "residual variance", and the plane check
follows Gashler and Martinez (2011). What I add is the measuring, a program that can also say no,
and a page to try it on.

## Results

The shapes are made up, so their true flat form is known. Only the judging uses it, never the
program. The **map error** compares all distances on a map with the true ones, after the best change
of scale: 0.02 means 2% off. A map is good up to 0.1.

**Noise** moves every dot by a random amount in each direction, and its number is the standard
deviation. For comparison: the nearest neighbour of a dot is about 0.9 away, the next layer of the
roll about 6.

### One wrong edge

![Map error of 100 rolls with 0, 1, 2, 4 and 8 wrong edges](results/figures/one_edge.png)

These are not invented edges. A usual graph with 10 or 12 neighbours makes them by itself. They look
harmless: half of them are shorter than 6.4, which is about the gap between two layers. But the true
way between their ends is ten times as long. More wrong edges make the map a little worse. Most of
the damage is done by the first one.

### The alarm

![Misfit against map error for 7,500 maps, with the limit at 0.006](results/figures/alarm.png)

Every dot is one map: the 15 graphs of 500 rolls, from no noise to very strong noise.

### The repair

<!-- results:repair -->
| Noise | My notebook's setting | Usual map, best of ten settings | This tool | Trusted by this tool | Wrong edges removed by hand |
| --- | --: | --: | --: | --: | --: |
| 0 | 19 (0.334) | 85 (0.037) | 100 (0.010) | 100, 0 wrong | 100 (0.009) |
| 0.1 | 17 (0.354) | 81 (0.040) | 100 (0.011) | 100, 0 wrong | 100 (0.011) |
| 0.3 | 6 (0.384) | 64 (0.053) | 100 (0.020) | 100, 0 wrong | 100 (0.019) |
| 0.5 | 0 (0.487) | 44 (0.319) | 81 (0.034) | 81, 0 wrong | 100 (0.027) |
| 1 | 0 (0.612) | 0 (0.609) | 0 (0.613) | 0, 0 wrong | 100 (0.051) |

Good maps of 100 test rolls with 500 points, and in brackets the median map error of all of them. A good map has a map error of at most 0.1. My notebook's setting: 8 neighbours. Usual map: 5 to 30 neighbours, for each roll the setting with the smallest misfit.
<!-- /results -->

![Good maps against noise: the notebook's setting, the usual map, this tool, wrong edges removed by hand](results/figures/repair.png)

Few neighbours avoid wrong edges, but then the ways zigzag from point to point and get too long.
That is why the usual map is less exact even where it is good. The repair can start from 20
neighbours and take out what leaves the sheet.

Up to a noise of 0.3 the repaired maps are as good as if I had removed the wrong edges by hand,
knowing the truth. At 0.5 the program refuses 19 of 100 rolls, although one of its 15 maps was good
on 17 of them. At 1 the noise is larger than the distance to the nearest neighbour, and it refuses
every roll.

Which part does the work?

<!-- results:ways -->
| Noise | Both ends must choose | Plane check | This tool (both) | Cut the busiest edge | This tool on the same rolls as cutting |
| --- | --: | --: | --: | --: | --: |
| 0 | 96 of 100 | 100 of 100 | 100 of 100 | 29 of 30 | 30 of 30 |
| 0.1 | 96 of 100 | 98 of 100 | 100 of 100 | 29 of 30 | 30 of 30 |
| 0.3 | 95 of 100 | 90 of 100 | 100 of 100 | 26 of 30 | 30 of 30 |
| 0.5 | 63 of 100 | 45 of 100 | 81 of 100 | 21 of 30 | 24 of 30 |
| 1 | 0 of 100 | 0 of 100 | 0 of 100 | 0 of 30 | 0 of 30 |

Rolls whose map is good and trusted. A good map has a map error of at most 0.1. Each way alone follows the same rule: a usual graph stays when its map can be trusted, else the best repaired graph that can be trusted is taken. Trusted but wrong, all noise levels together: both ends must choose: 0 of 350; plane check: 0 of 333; this tool (both): 0 of 381; cut the busiest edge: 12 of 117.
<!-- /results -->

With little noise, asking both ends is nearly enough. With more noise the two parts together find
clearly more maps than either alone. Cutting the busiest edge again and again (Cukierski and Foran
2008) was my first idea, because it goes straight for the wrong edge. It has to find all ways again
after every cut, so I tried it on 30 rolls only. It finds fewer maps, and only here were some
trusted and wrong. The program does not use it.

### When can a map be trusted?

<!-- results:trust -->
| Points | Runs | A right map among the 15 | Trusted | Of these wrong | Misfit alone: trusted | Misfit alone: of these wrong |
| --- | --: | --: | --: | --: | --: | --: |
| 100 | 750 | 102 | 84 | 1 of 84 | 91 | 1 of 91 |
| 200 | 750 | 147 | 114 | 2 of 114 | 121 | 2 of 121 |
| 300 | 750 | 245 | 186 | 1 of 186 | 198 | 1 of 198 |
| 500 | 375 | 161 | 136 | 0 of 136 | 143 | 0 of 143 |
| All | 2625 | 655 | 520 | 4 of 520 | 553 | 4 of 553 |

Runs on test seeds, all shapes and noise levels together. A map is right when its map error is at most 0.1; no map of a bowl or a tube is right. Trusted: misfit at most 0.006, no edge on more than 0.25 of all ways, no links. Misfit alone: trusted by the misfit only.
<!-- /results -->

Five shapes, 100 to 500 points, three levels of noise, all with new random numbers. The program is
careful: one of its 15 maps was right in 655 runs, and it trusted a right one in 516. The 4 wrong
ones all had 300 points or fewer.

One of my two limits failed this test. On the data where I chose it, "no edge with more than 25% of
all ways" cut the wrong maps from 9 to 2. On the new data they went up from 2 to 4, and 26 right
maps were lost. When a limit refuses one graph, the program takes another, and that one can be
wrong. The limit is still in the program: a rule that is changed after seeing the test is not tested
any more.

### Other shapes

<!-- results:shapes -->
| Shape | Nothing to repair | Repaired | No map to trust | Trusted but wrong | Way error before | Way error after | Made worse |
| --- | --: | --: | --: | --: | --: | --: | --: |
| Swiss roll | 10 | 40 | 0 | 0 | 0.375 | 0.010 | 0 |
| S-curve | 50 | 0 | 0 | 0 | 0.012 | 0.012 | 0 |
| Half ball (bowl) | 0 | 0 | 50 | 0 | 0.018 | 0.018 | 0 |
| Tube | 0 | 0 | 50 | 0 | 0.022 | 0.022 | 0 |
| Roll with a window | 4 | 45 | 1 | 0 | 0.359 | 0.014 | 0 |
| Pictures of a house | 50 | 0 | 0 | - | - | - | - |
| The same with noise | 7 | 5 | 38 | - | - | - | - |

Each shape 50 times, 500 points, noise 0.1 for the surfaces, 0.05 for the noisy pictures. Way error: median, for the best usual graph that this tool tries (before) and for the graph it takes (after). Made worse: way error higher by more than 0.005. A bowl or a tube has no flat map, so every trusted map of one is wrong. For pictures the true ways are not known. Good maps that were not trusted: Swiss roll 0 of 50; S-curve 0 of 50; Roll with a window 0 of 49. How well the two angles can be read from the map (median R2 of a straight-line fit, 1 is exact): pictures of a house: turn 1.00, tilt 0.94; the same with noise: turn 1.00, tilt 0.92.
<!-- /results -->

No graph got worse, and no wrong map was trusted. The S-curve needs no repair, because its layers
are far apart. The roll with a window has a hole in the middle of the paper, and the ways must go
around it. It still got a good map 49 of 50 times.

![A map of pictures of a house: one direction is how far it is turned, the other how far it is tilted](results/figures/pictures.png)

The pictures have 400 pixels each, so every picture is a point in a space of 400 dimensions. But
only two things differ between them: how far the house is turned and how far it is tilted. The map
shows both. With a little noise on every pixel the program refuses 38 of 50 maps, although both
angles can still be read from them. There it is too strict.

### Other methods

<!-- results:methods -->
| Method | Best setting for each roll | One setting for all rolls | That setting | Neighbours kept |
| --- | --: | --: | --: | --: |
| PCA | 0 (0.573) | 0 (0.573) | - | 0.937 |
| Classical MDS | 0 (0.573) | 0 (0.573) | - | 0.937 |
| LLE | 0 (0.357) | 0 (0.366) | 6 | 0.947 |
| Isomap | 12 (0.054) | 12 (0.063) | 6 | 0.997 |
| t-SNE | 0 (0.499) | 0 (0.499) | 5 | 0.996 |
| UMAP | 0 (0.217) | 0 (0.217) | 15 | 0.997 |
| This tool (without the truth) | 20 (0.010) | 20 (0.010) | - | 1.000 |

Good maps of 20 test rolls with 500 points and noise 0.03, and in brackets the median map error. A good map has a map error of at most 0.1. Both kinds of setting are chosen with the truth, except for this tool, which never sees it. A setting is a number of neighbours, or the perplexity for t-SNE. Neighbours kept: trustworthiness (1 is all), median, at the best setting for each roll. This tool said that no map can be trusted on 0 of 20 rolls, and trusted a wrong map on 0 of 20. Other noise levels: [results/summary.md](results/summary.md).
<!-- /results -->

t-SNE and UMAP keep nearly all neighbours together, which is what they are made for. But the
distances on their maps are 50% and 22% off. Counting kept neighbours does not show that, and my
notebook judged its maps of real data by nothing else.

### More points

<!-- results:size -->
| Points | Noise | Good maps | Trusted | Map error | Map error, wrong edges removed by hand | Seconds |
| --: | --: | --: | --: | --: | --: | --: |
| 250 | 0.3 | 6 of 20 | 7, 1 wrong | 0.596 | 0.024 | 0.5 |
| 250 | 1 | 0 of 20 | 0, 0 wrong | 0.617 | 0.058 | 0.5 |
| 500 | 0.3 | 20 of 20 | 20, 0 wrong | 0.019 | 0.019 | 2.1 |
| 500 | 1 | 0 of 20 | 0, 0 wrong | 0.615 | 0.051 | 1.9 |
| 1000 | 0.3 | 20 of 20 | 20, 0 wrong | 0.019 | 0.016 | 9.7 |
| 1000 | 1 | 0 of 20 | 0, 0 wrong | 0.607 | 0.049 | 7.9 |
| 2000 | 0.3 | 10 of 10 | 10, 0 wrong | 0.016 | 0.015 | 51.3 |
| 2000 | 1 | 0 of 10 | 0, 0 wrong | 0.604 | 0.046 | 39.4 |

This tool on test rolls. A good map has a map error of at most 0.1. Map errors and seconds: medians over the rolls. Seconds: one call, one process.
<!-- /results -->

More points help only a little. With noise 1 the answer is "no map" for every roll, even with 2,000
points. With 250 points the dots lie too far apart: the program refuses 13 of 20 rolls, and one of
the 7 maps that it trusts is wrong. Twice as many points take about five times as long.

### Handwritten digits

The second data set of my notebook: 1,000 handwritten digits, 64 pixels each. For all 6 samples that
I tried, the answer is "no map can be trusted". The misfit of the flat map is about 60 times the
limit, and with 10 dimensions instead of 2 it is still 10 times the limit. So the distances between
two digits on such a map say little. Groups of equal digits can still be real: that is a question of
neighbours, not of distances.

## Use it on your own data

Python 3.11 or newer.

```bash
pip install -e .
unroll points.csv --out map.csv --picture map.png
unroll demo roll --seed 1       # or s, bowl, tube, window, pictures
```

The file needs a line of column names, then one point in each row, numbers only. `--color COLUMN`
uses a column only to colour the picture, `--ignore COLUMN` leaves one out, and `--scale` gives all
columns the same weight. From a long file it draws 1,500 rows, because the memory grows with the
square of the rows (`--sample` changes that). This is what `unroll demo roll --seed 1` prints:

```
demo roll: 500 points, 3 columns, noise 0.1, seed 1

                                          neighbours     edges   misfit
Usual map                                          8     2,319   0.1342
Usual map                                         20     5,694   0.2548
Repaired: within 30 degrees of the sheet          20     5,503   0.0002

The usual map cannot be trusted. 191 of the edges with 20 neighbours are
short cuts or in doubt, and without them the map fits.
The busiest of them carried 6% of all ways between the points.
You can trust the distances on the map (misfit at most 0.006).
Map error against the truth: usual map 0.420, repaired 0.009.
```

## What changed from my notebook

The notebook compared six methods on one roll and on handwritten digits, and wrote classical scaling
from scratch.

![Good maps and wrong edges for 5 to 30 neighbours on 100 rolls](results/figures/luck.png)

- **Its best setting was luck.** With 8 neighbours its roll had no wrong edge, and the notebook says
  that they appear from 10 neighbours on. On 81 of 100 other rolls they are there at 8.
- **It chose the setting with the answer.** It kept the number of neighbours whose map was closest
  to the true sheet. For real data nobody has that sheet. The misfit does the job without it: 84
  good maps of 100 rolls, the same number as with the truth.
- **It did not notice ruined maps.** A setting only counted as failed when its graph fell into
  pieces.

## Files

| File in `src/unroll` | What it does |
|---|---|
| `graph.py` | The neighbour graph, the shortest ways, and how many of them use each edge |
| `maps.py` | The flat map, the misfit and the measures against the truth |
| `repair.py` | The 15 graphs, the choice, and when to trust a map |
| `shapes.py` | The test shapes with their true flat form |
| `table.py` | Reading and writing CSV files |
| `report.py` | The result in words and as a picture |
| `cli.py` | The command `unroll` |

`web/unroll.js` is the same method in JavaScript. Its tests compare it with the Python version.

To run the experiments again (about two hours on my 4-core laptop):

```bash
pip install -e .[dev,experiments]
python experiments/run.py        # writes results/*.csv; --quick for a trial of a minute
python experiments/report.py     # writes results/summary.md and fills the tables above
python experiments/figures.py    # draws results/figures

pytest
node --test web/unroll.test.mjs web/page.test.mjs   # the second one needs Chrome or Edge
```

The seeds are fixed. The same command gives the same files on the same computer, except for the
seconds. All tables are in [results/summary.md](results/summary.md).

## What I learned

- **Look at what hangs on a single link.** 2,900 right edges did not help against one wrong one.
- **Give the opponent its best setting.** My first comparison offered the usual method three
  settings, all with too many neighbours. It got 17 good maps where ten settings give it 81.
- **Test a rule where it was not made.** One of my two limits looked useful until I tried it on new
  data.
- **A program that can say no is worth more.** Its yes means something.

## Limitations

- Ways go around a hole in the sheet, so they are longer than on the paper. The window above is one
  ninth of the sheet. A larger hole can do more harm.
- "No map" does not say why. It can be wrong edges, noise, too few points or a shape that is not
  flat.
- The limits come from five made-up shapes with 100 to 500 points. Other data may need others.
- Time and memory grow fast: 2,000 points take 51 seconds.
- A trusted map can be wrong. It happened 4 times in 520.

## References

- Balasubramanian and Schwartz (2002), [The Isomap algorithm and topological
  stability](https://doi.org/10.1126/science.295.5552.7a), Science 295.
- Cukierski and Foran (2008), [Using betweenness centrality to identify manifold
  shortcuts](https://doi.org/10.1109/ICDMW.2008.39), ICDM Workshops.
- Gashler and Martinez (2011), [Tangent space guided intelligent neighbor
  finding](https://doi.org/10.1109/IJCNN.2011.6033560), IJCNN.
- Gashler and Martinez (2012), [Robust manifold learning with
  CycleCut](https://doi.org/10.1080/09540091.2012.664122), Connection Science 24. Another repair,
  which I did not try.
- Tenenbaum, de Silva and Langford (2000), [A global geometric framework for nonlinear
  dimensionality reduction](https://doi.org/10.1126/science.290.5500.2319), Science 290.
- Venna and Kaski (2001), [Neighborhood preservation in nonlinear projection
  methods](https://doi.org/10.1007/3-540-44668-0_68), ICANN. The measure "neighbours kept".

The digits are from the UCI Machine Learning Repository, as they come with scikit-learn.

This began as a course project. The original notebook is in
[notebooks/](notebooks/original_notebook.ipynb).

## License

[MIT](LICENSE).
