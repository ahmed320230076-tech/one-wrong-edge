# One wrong edge

[![tests](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

Take a long strip of paper with 500 dots on it and roll it up. A program is told only where the dots
are in space. Can it find the flat strip again?

The usual method joins every dot to its nearest neighbours and walks from dot to dot along these
edges. The length of a walk stands for the distance on the paper, and from all these distances it
draws a flat map. That works as long as no edge jumps from one layer of the roll to the next.

How many such edges does it take to ruin the map? One is enough, among 2,900 right ones. I took 100
rolls with very little noise, removed every wrong edge from their graphs with the truth at hand, and
put a single one back. Not one good map was left, and the usual method draws the ruined ones without
a warning.

This project notices the damage, repairs the graph, and says so when no map can be trusted:

1. **One wrong edge changes the whole map.** A quarter of all pairs of dots now have their way
   through this edge. The distances on the map were 2% off before. Now they are 33% off.
2. **The damage shows without knowing the truth.** The program compares the ways along the edges
   with the distances on the finished map. On 7,500 maps this alarm found 4,052 of the 4,053 bad
   ones, and it also rang for 84 of the 3,447 good ones.
3. **The repair works, and so does a much simpler one.** On 300 rolls with little noise the usual
   method gave 258 good maps, although it got 23 settings for each roll and kept the map with the
   smallest misfit. With the repair all 300 are good, and their distances are 1% off instead of 4%.
   But one line of code does it, too: join two dots only if both choose each other. With the same 23
   settings it also gives 300 good maps, 2% off. My longer repair pays on a sheet with a hole.
4. **Sometimes the right answer is "no map".** I tried it on 2,625 new data sets. It refused all
   1,050 bowls and tubes, which cannot be laid flat without cutting or stretching them. It trusted
   520 maps, and 4 of them were wrong.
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
calculates 1 − r² between the two, the *misfit*. Here r is the correlation: it is 1 when the pairs,
drawn as way against distance, lie on one straight line. So the misfit is 0 when ways and map agree
perfectly. A short cut makes many ways too short. No flat map has room for such ways, so the misfit
jumps.

**The repair.** The program does not search for the wrong edge. It makes 15 graphs, with 8, 12 and
20 neighbours in five versions each:

- the usual graph;
- *both ends must choose*: an edge stays only if each end is among the nearest neighbours of the
  other;
- *plane check*, in three strengths: close to a point, the sheet is nearly flat. An edge that leaves
  this local plane by more than 45, 30 or 20 degrees goes.

The numbers 8, 12 and 20 and the three angles come from small trials on a few other rolls.

**The choice.** A map is trusted if its misfit is at most 0.006, if its graph held together without
extra edges, and if no single edge carries more than 25% of all ways. When a usual graph gives such
a map, nothing is changed. Otherwise the program looks for such maps among the repaired graphs and
takes the one with the smallest misfit. When there is none, the answer is "no map can be trusted".

I chose the two limits on 2,625 data sets that are not used for the results: they trust as many
right maps as possible, with at most 1 wrong one in 200.

None of the parts is new. That one short cut can ruin the map has been known since 2002
(Balasubramanian and Schwartz). The misfit is Tenenbaum's "residual variance", and the plane check
follows Gashler and Martinez (2011). What I add is the measuring, a program that can also say no,
and a page to try it on.

## Results

The shapes are made up, so their true flat form is known. Only the judging uses it, never the
program. The **map error** compares all distances on a map with the true ones, after the best change
of scale: 0.02 means 2% off, and large gaps count more than small ones. A map is good up to 0.1.

**Noise** moves every dot by a random amount in each direction, and its number is the standard
deviation. For comparison: the nearest neighbour of a dot is about 0.9 away, the next layer of the
roll about 6.

### One wrong edge

![Map error of 100 rolls with 0, 1 and 2 wrong edges, 98 with 4 and 94 with 8](results/figures/one_edge.png)

These are not invented edges. A usual graph with 10 or 12 neighbours makes them by itself. They look
harmless: half of them are shorter than 6.4, which is about the gap between two layers. But the true
way between their ends is ten times as long. More wrong edges make the map a little worse. Most of
the damage is done by the first one.

### The alarm

![Misfit against map error for 7,500 maps, with the limit at 0.006](results/figures/alarm.png)

Every dot is one map: the 15 graphs of 500 rolls, from no noise to very strong noise.

### The repair

<!-- results:repair -->
| Noise | My notebook's setting | Usual map, best of 23 settings | Both ends must choose, 8 neighbours | This tool | Trusted by this tool | Wrong edges removed by hand |
| --- | --: | --: | --: | --: | --: | --: |
| 0 | 19 (0.334) | 92 (0.037) | 99 (0.047) | 100 (0.010) | 100, 0 wrong | 100 (0.009) |
| 0.1 | 17 (0.354) | 88 (0.040) | 99 (0.046) | 100 (0.011) | 100, 0 wrong | 100 (0.011) |
| 0.3 | 6 (0.384) | 78 (0.053) | 99 (0.049) | 100 (0.020) | 100, 0 wrong | 100 (0.019) |
| 0.5 | 0 (0.487) | 57 (0.075) | 93 (0.053) | 81 (0.034) | 81, 0 wrong | 100 (0.027) |
| 1 | 0 (0.612) | 0 (0.599) | 0 (0.588) | 0 (0.613) | 0, 0 wrong | 100 (0.051) |

Good maps of 100 test rolls with 500 points, and in brackets the median map error of all of them. A good map has a map error of at most 0.1. My notebook's setting: 8 neighbours. Usual map: 2 to 24 neighbours, for each roll the number with the smallest misfit. By hand: with the truth, from graphs with 8, 12 and 20 neighbours; the smallest misfit counts.
<!-- /results -->

![Good maps against noise: the notebook's setting, the usual map, the rule that both ends must choose, this tool, wrong edges removed by hand](results/figures/repair.png)

Few neighbours avoid wrong edges, but then the ways zigzag from point to point and get too long,
some more than others. A change of scale cannot repair that. So the usual map is less exact even
where it is good. The repair can start from 20 neighbours and take out what leaves the sheet.

Up to a noise of 0.3 the repaired maps are as good as if I had removed the wrong edges by hand,
knowing the truth. At 0.5 the program refuses 19 of 100 rolls, although one of its 15 maps was good
on 17 of them. At 1 the noise brings the layers of a typical roll as close as 2.4 to each other, a
usual graph with 8 neighbours has about 100 wrong edges, and the program refuses every roll.

The green line needs no choice at all: always 8 neighbours, and both ends must choose. At a noise of
0.5 it gives more good maps than my program, 93 to 81. But its distances are 5% off, and only about
half of its good maps can be shown to be good with my limits.

### Is there something simpler?

<!-- results:ways -->
| Way to make the graph | Graphs | Noise 0 | Noise 0.1 | Noise 0.3 | Noise 0.5 | Noise 1 | Map error | New data: right | New data: wrong |
| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| Usual graph, 2 to 24 neighbours | 23 | 70 | 71 | 54 | 30 | 0 | 0.043 | 348 | 2 |
| All points within a radius, 16 radii | 16 | 100 | 100 | 96 | 66 | 0 | 0.014 | 484 | 8 |
| Both ends must choose, 2 to 24 neighbours | 23 | 99 | 100 | 98 | 85 | 0 | 0.019 | 482 | 2 |
| Both ends must choose, 8, 12 or 20 neighbours | 3 | 96 | 96 | 94 | 63 | 0 | 0.025 | 406 | 1 |
| Plane check, 8, 12 or 20 neighbours | 9 | 100 | 98 | 90 | 45 | 0 | 0.011 | 476 | 4 |
| This tool | 15 | 100 | 100 | 100 | 81 | 0 | 0.013 | 516 | 4 |
| Cut the busiest edge | up to 82 | 29 of 30 | 29 of 30 | 26 of 30 | 21 of 30 | 0 of 30 | 0.026 | - | - |

Noise: how many maps of the 100 test rolls are good and trusted; cutting was tried on 30 of them. Map error: median over the rolls with noise up to 0.3. New data: the 2,625 data sets of "When can a map be trusted?", how many trusted maps are right and how many are wrong. Each way chooses among its own graphs only, with the misfit and the limits of this tool. Trusted but wrong on the rolls: all points within a radius, 16 radii: 1 of 363; cut the busiest edge: 12 of 117.
<!-- /results -->

Yes. Keep an edge only if both ends choose each other, try 23 numbers of neighbours, and take the
map with the smallest misfit. With the same limits for trust this gives as many good maps of rolls
as my program: 382 and 381 of 500. On the new data it finds 482 right maps and my program 516. It
trusts 2 wrong ones there, and my program 4.

What is the plane check good for, then? For a sheet with a hole. Among the new data are 525 rolls
with a window cut into the paper. My program found a right map for 73 of them and the simple rule
for 38. On the S-curve the simple rule was ahead, 350 to 339. My maps of rolls are also a little
more exact, 1.3% off instead of 1.9%.

The limits for trust were chosen for my program, so the other ways might do a little better with
limits of their own. If I began again, I would start with the simple rule and many settings.

Cutting the busiest edge again and again (Cukierski and Foran 2008) was my first idea, because it
goes straight for the wrong edge. It has to find all ways again after every cut, so I tried it on 30
rolls only, with at most 40 cuts for each graph. With strong noise many graphs have more wrong edges
than that. The program does not use it.

### When can a map be trusted?

The 2,625 new data sets are five shapes with 100 to 500 points and three levels of noise. Their
random numbers were not used to choose the limits (75 of the rolls are also in the repair table).
The program is careful: one of its 15 maps was right in 655 runs, and it trusted a right one in 516.
It also trusted 4 wrong ones, all with 300 points or fewer. That is 1 in 130 and not the 1 in 200
that I aimed for, but 4 cases are too few to know the true share well.

One of my two limits is not proven. On the data where I chose it, "no edge with more than 25% of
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

Each shape 50 times, 500 points, noise 0.1 for the surfaces, 0.05 for the noisy pictures. Way error: like the map error, but for the ways in the graph and without a change of scale; median, for the best usual graph that this tool tries (before) and for the graph it takes (after). Made worse: way error higher by more than 0.005. A bowl or a tube has no flat map, so every trusted map of one is wrong. For pictures the true ways are not known. Good maps that were shown but not trusted: Swiss roll 0 of 50; S-curve 0 of 50; Roll with a window 0 of 49. How well the two angles can be read from the map (median R2 of a straight-line fit, 1 is exact): pictures of a house: turn 1.00, tilt 0.94; the same with noise: turn 1.00, tilt 0.92.
<!-- /results -->

On these 250 surfaces no graph got worse, and no wrong map was trusted. The S-curve needs no repair
here. Its layers are as close as those of the roll, but its sheet is only a quarter as large, so the
points lie about twice as close together. With 100 points instead of 500 it does need a repair, in
28 of 50 runs. The roll with a window has a hole in the middle of the paper, and the ways must go
around it. It still got a good map 49 of 50 times.

![A map of pictures of a house: one direction is how far it is turned, the other how far it is tilted](results/figures/pictures.png)

The pictures have 400 pixels each, so every picture is a point in a space of 400 dimensions. But
only two things differ between them: how far the house is turned and how far it is tilted. The map
shows both. With a little noise on every pixel the program refuses 38 of 50 maps, although both
angles can still be read from them. There it is too strict.

### Other methods

<!-- results:methods -->
| Method | Best setting for each roll, chosen with the truth | One setting for all rolls | That setting | Neighbours kept |
| --- | --: | --: | --: | --: |
| PCA | 0 (0.573) | 0 (0.573) | - | 0.937 |
| Classical MDS | 0 (0.573) | 0 (0.573) | - | 0.937 |
| LLE | 0 (0.354) | 0 (0.366) | 6 | 0.947 |
| Isomap | 19 (0.039) | 18 (0.049) | 5 | 0.997 |
| t-SNE | 0 (0.499) | 0 (0.499) | 5 | 0.996 |
| UMAP | 0 (0.217) | 0 (0.217) | 15 | 0.997 |
| This tool (without the truth) | 20 (0.010) | 20 (0.010) | - | 1.000 |

Good maps of 20 test rolls with 500 points and noise 0.03, and in brackets the median map error. A good map has a map error of at most 0.1. Both kinds of setting are chosen with the truth, except for this tool, which never sees it. A setting is a number of neighbours, or the perplexity for t-SNE. Neighbours kept: trustworthiness (1 is all), median, at the best setting for each roll. This tool said that no map can be trusted on 0 of 20 rolls, and trusted a wrong map on 0 of 20. Other noise levels: [results/summary.md](results/summary.md).
<!-- /results -->

t-SNE and UMAP keep nearly all neighbours together, which is what they are made for. But the
distances on their maps are 50% and 22% off. Counting kept neighbours does not show that, and my
notebook judged its maps of real data by nothing else.

### More points

With noise 0.3 more points help a lot. With 250 points the program refuses 13 of 20 rolls, and one
of the 7 maps that it trusts is wrong. With 500 points all 20 maps are good. The usual method
catches up: with the best of 8, 12 and 20 neighbours it gives 2 good maps of 20 with 500 points, 17
with 1,000 and 10 of 10 with 2,000. Then nothing is left to repair. With noise 1 more points do not
help: the answer is "no map" for every roll, even with 2,000 points. Twice as many points take about
five times as long.

### Handwritten digits

The second data set of my notebook: 1,000 handwritten digits, 64 pixels each. For all 6 samples that
I tried, the answer is "no map can be trusted". The misfit of the flat map is about 60 times the
limit, and with 10 dimensions instead of 2 it is still 10 times the limit. The correlation between
the ways and the distances on the map is only 0.8, so a distance between two digits is a rough one
there. Groups of equal digits can still be real: that is a question of neighbours, not of distances.

## Use it on your own data

Python 3.11 or newer.

```bash
pip install -e .
unroll points.csv --out map.csv --picture map.png
unroll demo roll --seed 1       # or s, bowl, tube, window, pictures
```

The file needs a line of column names, then one point in each row, numbers only, and at least 30
rows (the limits were tested from 100 points on). `--color COLUMN` uses a column only to colour the
picture, `--ignore COLUMN` leaves one out, and `--scale` gives all columns the same weight. From a
long file it draws 1,500 rows, because the memory grows with the square of the rows (`--sample`
changes that). This is what `unroll demo roll --seed 1` prints:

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

![Good maps and wrong edges for 2 to 24 neighbours on 100 rolls](results/figures/luck.png)

- **Its best setting was luck.** With 8 neighbours its roll had no wrong edge, and the notebook says
  that they appear from 10 neighbours on. On 81 of 100 other rolls they are there at 8.
- **It chose the setting with the answer.** It kept the number of neighbours whose map was closest
  to the true sheet. For real data nobody has that sheet. The misfit does the job without it: at the
  noise of the notebook (0.03) it gives 91 good maps of 100 rolls, the same number as with the
  truth.
- **It could notice a ruined map only where the truth was known.** On the roll it counted the wrong
  edges. On the digits a setting only counted as failed when its graph fell into pieces.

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
- **Ask what a much simpler method would do.** I built 15 graphs. An independent check then tried
  one line of code, and on rolls it does as well. The alarm is the part that matters: with it,
  almost any repair works.
- **Give the opponent its best setting.** My first comparison offered the usual method three
  settings, all with too many neighbours. It got 17 good maps where 23 settings give it 88.
- **Test a rule where it was not made.** One of my two limits looked useful until I tried it on new
  data.
- **A program that can say no is worth more.** Its yes means something.

## Limitations

- Ways go around a hole in the sheet, so they are longer than on the paper. The window above is one
  ninth of the sheet. A larger hole can do more harm.
- "No map" does not say why. It can be wrong edges, noise, too few points or a shape that is not
  flat. Long thin strips are refused, too, even when the map is perfect: all ways pass through the
  middle, so one edge there can carry more than 25% of them.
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

The digits are [Optical Recognition of Handwritten
Digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits) by Alpaydin
and Kaynak from the UCI Machine Learning Repository (CC BY 4.0), as they come with scikit-learn.

This began as a course project. The original notebook is in
[notebooks/](notebooks/original_notebook.ipynb).

## License

[MIT](LICENSE).
