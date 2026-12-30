# Results

Written by `python experiments/report.py` from the CSV files in this folder. Map errors are medians over rolls.

## One wrong edge

| Wrong edges added | Good maps | Map error | Pairs of points whose way uses one | Misfit |
| --: | --: | --: | --: | --: |
| 0 | 100 of 100 | 0.019 | 0% | 0.0009 |
| 1 | 0 of 100 | 0.327 | 25% | 0.0459 |
| 2 | 0 of 100 | 0.366 | 27% | 0.0732 |
| 4 | 0 of 98 | 0.400 | 29% | 0.0959 |
| 8 | 0 of 94 | 0.443 | 33% | 0.1452 |

Counted on 100 test rolls (500 points, noise 0.03). First all wrong edges were removed from the usual graph with 10 neighbours, with the truth at hand. Then some were put back. A roll with too few wrong edges to put back is left out of that row. Map error, pairs and misfit: medians over the rolls. A good map has a map error of at most 0.1.

## Was the notebook's roll lucky?

| Neighbours | Wrong edges | Good maps | Map error | My notebook's roll |
| --- | --: | --: | --: | --: |
| 2 | 0 | 0 of 100 | 0.249 | not good (0.254) |
| 3 | 0 | 3 of 100 | 0.191 | not good (0.154) |
| 4 | 0 | 62 of 100 | 0.089 | not good (0.156) |
| 5 | 0 | 83 of 100 | 0.053 | good (0.039) |
| 6 | 0 | 62 of 100 | 0.050 | good (0.034) |
| 7 | 1 | 36 of 100 | 0.317 | good (0.030) |
| 8 | 2 | 19 of 100 | 0.340 | good (0.028) |
| 9 | 5 | 6 of 100 | 0.386 | not good (0.349) |
| 10 | 9 | 1 of 100 | 0.431 | not good (0.366) |
| 11 | 16 | 0 of 100 | 0.473 | not good (0.365) |
| 12 | 25 | 0 of 100 | 0.522 | not good (0.576) |
| 13 | 36 | 0 of 100 | 0.566 | not good (0.606) |
| 14 | 52 | 0 of 100 | 0.586 | not good (0.606) |
| 15 | 72 | 0 of 100 | 0.596 | not good (0.623) |
| 16 | 96 | 0 of 100 | 0.601 | not good (0.584) |
| 17 | 120 | 0 of 100 | 0.605 | not good (0.587) |
| 18 | 154 | 0 of 100 | 0.606 | not good (0.601) |
| 19 | 190 | 0 of 100 | 0.606 | not good (0.605) |
| 20 | 234 | 0 of 100 | 0.608 | not good (0.607) |
| 21 | 286 | 0 of 100 | 0.609 | not good (0.607) |
| 22 | 347 | 0 of 100 | 0.611 | not good (0.614) |
| 23 | 414 | 0 of 100 | 0.611 | not good (0.614) |
| 24 | 492 | 0 of 100 | 0.612 | not good (0.614) |
| The best for each roll, chosen with the truth | 0 | 91 of 100 | 0.037 | good (0.028) |
| The best for each roll, chosen by the misfit | 0 | 91 of 100 | 0.038 | good (0.028) |

The usual graph on 100 test rolls (500 points, noise 0.03). Wrong edges and map error: medians over the rolls. My notebook used 8 neighbours and one roll, seed 42, which is not among the test rolls. A good map has a map error of at most 0.1.

## The repair, by noise

| Noise | My notebook's setting | Usual map, best of 23 settings | Both ends must choose, 8 neighbours | This tool | Trusted by this tool | Wrong edges removed by hand |
| --- | --: | --: | --: | --: | --: | --: |
| 0 | 19 (0.334) | 92 (0.037) | 99 (0.047) | 100 (0.010) | 100, 0 wrong | 100 (0.009) |
| 0.1 | 17 (0.354) | 88 (0.040) | 99 (0.046) | 100 (0.011) | 100, 0 wrong | 100 (0.011) |
| 0.3 | 6 (0.384) | 78 (0.053) | 99 (0.049) | 100 (0.020) | 100, 0 wrong | 100 (0.019) |
| 0.5 | 0 (0.487) | 57 (0.075) | 93 (0.053) | 81 (0.034) | 81, 0 wrong | 100 (0.027) |
| 1 | 0 (0.612) | 0 (0.599) | 0 (0.588) | 0 (0.613) | 0, 0 wrong | 100 (0.051) |

Good maps of 100 test rolls with 500 points, and in brackets the median map error of all of them. A good map has a map error of at most 0.1. My notebook's setting: 8 neighbours. Usual map: 2 to 24 neighbours, for each roll the number with the smallest misfit. By hand: with the truth, from graphs with 8, 12 and 20 neighbours; the smallest misfit counts.

## Which repair does the work?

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

## Other shapes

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

## When can a map be trusted?

| Points | Runs | A right map among the 15 | Trusted | Of these wrong | Misfit alone: trusted | Misfit alone: of these wrong |
| --- | --: | --: | --: | --: | --: | --: |
| 100 | 750 | 102 | 84 | 1 of 84 | 91 | 1 of 91 |
| 200 | 750 | 147 | 114 | 2 of 114 | 121 | 2 of 121 |
| 300 | 750 | 245 | 186 | 1 of 186 | 198 | 1 of 198 |
| 500 | 375 | 161 | 136 | 0 of 136 | 143 | 0 of 143 |
| All | 2625 | 655 | 520 | 4 of 520 | 553 | 4 of 553 |

Runs on test seeds, all shapes and noise levels together. A map is right when its map error is at most 0.1; no map of a bowl or a tube is right. Trusted: misfit at most 0.006, no edge on more than 25% of all ways, and no extra edges to hold the graph together. Misfit alone: trusted by the misfit only.

## Size

| Points | Noise | Usual map: good | This tool: good | Trusted | Map error | Map error, wrong edges removed by hand | Seconds |
| --: | --: | --: | --: | --: | --: | --: | --: |
| 250 | 0.3 | 0 of 20 | 6 of 20 | 7, 1 wrong | 0.596 | 0.024 | 0.5 |
| 250 | 1 | 0 of 20 | 0 of 20 | 0, 0 wrong | 0.617 | 0.058 | 0.5 |
| 500 | 0.3 | 2 of 20 | 20 of 20 | 20, 0 wrong | 0.019 | 0.019 | 2.1 |
| 500 | 1 | 0 of 20 | 0 of 20 | 0, 0 wrong | 0.615 | 0.051 | 1.9 |
| 1000 | 0.3 | 17 of 20 | 20 of 20 | 20, 0 wrong | 0.019 | 0.016 | 9.7 |
| 1000 | 1 | 0 of 20 | 0 of 20 | 0, 0 wrong | 0.607 | 0.049 | 7.9 |
| 2000 | 0.3 | 10 of 10 | 10 of 10 | 10, 0 wrong | 0.016 | 0.015 | 51.3 |
| 2000 | 1 | 0 of 10 | 0 of 10 | 0, 0 wrong | 0.604 | 0.046 | 39.4 |

Usual map: the best of 8, 12 or 20 neighbours, by the misfit. All other columns: this tool. A good map has a map error of at most 0.1. Map errors and seconds: medians over the test rolls. Seconds: one call, one process.

## Other methods

| Method | Best setting for each roll, chosen with the truth | One setting for all rolls | That setting | Neighbours kept |
| --- | --: | --: | --: | --: |
| PCA | 0 (0.573) | 0 (0.573) | - | 0.937 |
| Classical MDS | 0 (0.573) | 0 (0.573) | - | 0.937 |
| LLE | 0 (0.354) | 0 (0.366) | 6 | 0.947 |
| Isomap | 19 (0.039) | 18 (0.049) | 5 | 0.997 |
| t-SNE | 0 (0.499) | 0 (0.499) | 5 | 0.996 |
| UMAP | 0 (0.217) | 0 (0.217) | 15 | 0.997 |
| This tool (without the truth) | 20 (0.010) | 20 (0.010) | - | 1.000 |

Good maps of 20 test rolls with 500 points and noise 0.03, and in brackets the median map error. A good map has a map error of at most 0.1. Both kinds of setting are chosen with the truth, except for this tool, which never sees it. A setting is a number of neighbours, or the perplexity for t-SNE. Neighbours kept: trustworthiness (1 is all), median, at the best setting for each roll. This tool said that no map can be trusted on 0 of 20 rolls, and trusted a wrong map on 0 of 20. Other noise levels: [further down](#other-methods-all-noise-levels).

## Handwritten digits

| Dimensions | Misfit, other samples (median) | Misfit, my notebook's sample |
| --: | --: | --: |
| 1 | 0.6394 | 0.4951 |
| 2 | 0.3756 | 0.2880 |
| 3 | 0.2698 | 0.1761 |
| 4 | 0.1782 | 0.1187 |
| 5 | 0.1395 | 0.0914 |
| 6 | 0.1071 | 0.0726 |
| 7 | 0.0846 | 0.0614 |
| 8 | 0.0724 | 0.0514 |
| 9 | 0.0633 | 0.0478 |
| 10 | 0.0588 | 0.0436 |

Handwritten digits, 5 samples beside the notebook's own (not counted in the median), this tool's graph. The tool's answer with two dimensions on those samples: nothing to repair: 0 of 5, repaired: 0 of 5, no map can be trusted: 5 of 5. On the notebook's sample: no map can be trusted. A map is trusted only with a misfit of at most 0.006.

## The repair, with the middle half

| Noise | My notebook's setting | Usual map, best of 23 settings | Both ends must choose, 8 neighbours | This tool | Wrong edges removed by hand |
| --- | --: | --: | --: | --: | --: |
| 0 | 0.334 (0.313 to 0.383) | 0.037 (0.029 to 0.053) | 0.047 (0.041 to 0.057) | 0.010 (0.009 to 0.012) | 0.009 (0.009 to 0.010) |
| 0.1 | 0.354 (0.316 to 0.389) | 0.040 (0.030 to 0.060) | 0.046 (0.041 to 0.058) | 0.011 (0.010 to 0.013) | 0.011 (0.010 to 0.012) |
| 0.3 | 0.384 (0.341 to 0.440) | 0.053 (0.036 to 0.079) | 0.049 (0.040 to 0.059) | 0.020 (0.018 to 0.022) | 0.019 (0.017 to 0.020) |
| 0.5 | 0.487 (0.436 to 0.547) | 0.075 (0.051 to 0.183) | 0.053 (0.046 to 0.066) | 0.034 (0.030 to 0.051) | 0.027 (0.026 to 0.028) |
| 1 | 0.612 (0.604 to 0.618) | 0.599 (0.535 to 0.638) | 0.588 (0.558 to 0.610) | 0.613 (0.604 to 0.618) | 0.051 (0.049 to 0.053) |

Map error: median over the test rolls, and in brackets the middle half. Some graphs cleaned by hand show wrong edges again (noise 1: 84 of 100 rolls, median 2 in each of these): removing edges changes the median edge length, which the definition uses.

## The misfit as an alarm

| Noise | Good maps with misfit up to 0.006 | Bad maps with misfit above 0.006 |
| --- | --: | --: |
| 0 | 1053 of 1066 | 434 of 434 |
| 0.1 | 1059 of 1069 | 431 of 431 |
| 0.3 | 866 of 879 | 621 of 621 |
| 0.5 | 385 of 433 | 1066 of 1067 |
| 1 | 0 of 0 | 1500 of 1500 |

All maps of the 15 graphs on every test roll. Bad: map error above 0.1. This is the misfit alone, without the other two conditions of trust.

## How the two limits were chosen

| Misfit up to | busiest edge up to 0.2 | busiest edge up to 0.25 | busiest edge up to 0.3 | busiest edge up to 0.333 | busiest edge up to 0.4 | busiest edge up to 0.5 | busiest edge up to 1 |
| --- | --: | --: | --: | --: | --: | --: | --: |
| 0.002 | 296 / 0 | 306 / 0 | 307 / 0 | 307 / 0 | 307 / 0 | 307 / 0 | 307 / 0 |
| 0.003 | 383 / 0 | 403 / 0 | 408 / 0 | 408 / 0 | 408 / 1 | 408 / 1 | 408 / 1 |
| 0.004 | 425 / 0 | 453 / 0 | 471 / 0 | 472 / 0 | 473 / 1 | 473 / 1 | 473 / 1 |
| 0.005 | 459 / 0 | 506 / 0 | 522 / 0 | 523 / 1 | 525 / 3 | 525 / 4 | 525 / 4 |
| 0.006 | 480 / 0 | 536 / 2 | 553 / 4 | 553 / 5 | 556 / 7 | 556 / 9 | 556 / 9 |
| 0.007 | 493 / 1 | 561 / 5 | 580 / 8 | 583 / 9 | 587 / 13 | 585 / 18 | 585 / 18 |
| 0.008 | 500 / 5 | 572 / 10 | 600 / 15 | 602 / 18 | 606 / 21 | 604 / 28 | 604 / 28 |
| 0.009 | 500 / 10 | 581 / 13 | 611 / 20 | 613 / 24 | 617 / 29 | 615 / 39 | 615 / 39 |
| 0.01 | 501 / 13 | 585 / 18 | 616 / 31 | 619 / 35 | 625 / 42 | 622 / 54 | 623 / 54 |
| 0.011 | 500 / 16 | 590 / 24 | 625 / 38 | 626 / 44 | 632 / 53 | 630 / 68 | 631 / 67 |
| 0.012 | 500 / 18 | 589 / 30 | 626 / 45 | 628 / 51 | 635 / 61 | 633 / 77 | 634 / 76 |

Right maps trusted / wrong maps trusted, on 2625 runs of the tuning data. These are not results. The rule (most right maps, at most 1 wrong in 200 trusted) takes misfit 0.006 and busiest edge 0.25: the same as the pair in the package (0.006 and 0.25).

## Trust, for each shape and noise level

| Shape | Noise | Runs | A right map among the 15 | Trusted | Of these wrong | Misfit alone: trusted | Misfit alone: of these wrong |
| --- | --- | --: | --: | --: | --: | --: | --: |
| Swiss roll | 0.1 | 175 | 88 | 79 | 2 of 79 | 86 | 2 of 86 |
| Swiss roll | 0.5 | 175 | 49 | 27 | 0 of 27 | 40 | 0 of 40 |
| Swiss roll | 1 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |
| S-curve | 0.1 | 175 | 175 | 175 | 1 of 175 | 175 | 1 of 175 |
| S-curve | 0.5 | 175 | 170 | 157 | 0 of 157 | 163 | 1 of 163 |
| S-curve | 1 | 175 | 53 | 9 | 1 of 9 | 11 | 0 of 11 |
| Roll with a window | 0.1 | 175 | 81 | 58 | 0 of 58 | 59 | 0 of 59 |
| Roll with a window | 0.5 | 175 | 39 | 15 | 0 of 15 | 19 | 0 of 19 |
| Roll with a window | 1 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |
| Half ball (bowl) | 0.1 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |
| Half ball (bowl) | 0.5 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |
| Half ball (bowl) | 1 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |
| Tube | 0.1 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |
| Tube | 0.5 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |
| Tube | 1 | 175 | 0 | 0 | 0 of 0 | 0 | 0 of 0 |

Runs on test seeds, all numbers of points together. A map is right when its map error is at most 0.1; no map of a bowl or a tube is right. Trusted: misfit at most 0.006, no edge on more than 25% of all ways, and no extra edges to hold the graph together. Misfit alone: trusted by the misfit only.

## What the rule does, and what it costs

| Noise | A usual graph stayed | A repair was taken | No map trusted | although a good one was among the 15 | Good maps | Good maps if the smallest misfit always won |
| --- | --: | --: | --: | --: | --: | --: |
| 0 | 19 | 81 | 0 | 0 of 0 | 100 of 100 | 100 of 100 |
| 0.1 | 16 | 84 | 0 | 0 of 0 | 100 of 100 | 100 of 100 |
| 0.3 | 6 | 94 | 0 | 0 of 0 | 100 of 100 | 100 of 100 |
| 0.5 | 0 | 81 | 19 | 17 of 19 | 81 of 100 | 98 of 100 |
| 1 | 0 | 0 | 100 | 0 of 100 | 0 of 100 | 0 of 100 |

This tool on the test rolls. If the smallest misfit always won, no map would ever be refused, and nobody would know which maps to trust.

## Edges removed and edges left

| Noise | Repaired rolls | Right edges removed | as share of all edges | Rolls with wrong edges left | Wrong edges left |
| --- | --: | --: | --: | --: | --: |
| 0 | 81 | 4 | 0.1% | 0 of 81 | 0 |
| 0.1 | 84 | 14 | 0.2% | 0 of 84 | 0 |
| 0.3 | 94 | 159 | 3.6% | 0 of 94 | 0 |
| 0.5 | 81 | 723 | 24.7% | 17 of 81 | 0 |
| 1 | 0 | - | - | 0 of 0 | - |

The rolls that this tool repaired. Edge numbers: medians over these rolls. Share: of the edges of the plain graph with the same number of neighbours.

## Other methods, all noise levels

Noise 0.03:

| Method | Best setting for each roll, chosen with the truth | One setting for all rolls | That setting | Neighbours kept |
| --- | --: | --: | --: | --: |
| PCA | 0 (0.573) | 0 (0.573) | - | 0.937 |
| Classical MDS | 0 (0.573) | 0 (0.573) | - | 0.937 |
| LLE | 0 (0.354) | 0 (0.366) | 6 | 0.947 |
| Isomap | 19 (0.039) | 18 (0.049) | 5 | 0.997 |
| t-SNE | 0 (0.499) | 0 (0.499) | 5 | 0.996 |
| UMAP | 0 (0.217) | 0 (0.217) | 15 | 0.997 |
| This tool (without the truth) | 20 (0.010) | 20 (0.010) | - | 1.000 |

This tool said that no map can be trusted on 0 of 20 rolls, and trusted a wrong map on 0 of 20.

Noise 0.3:

| Method | Best setting for each roll, chosen with the truth | One setting for all rolls | That setting | Neighbours kept |
| --- | --: | --: | --: | --: |
| PCA | 0 (0.574) | 0 (0.574) | - | 0.928 |
| Classical MDS | 0 (0.574) | 0 (0.574) | - | 0.928 |
| LLE | 0 (0.384) | 0 (0.447) | 6 | 0.937 |
| Isomap | 16 (0.061) | 13 (0.075) | 5 | 0.994 |
| t-SNE | 0 (0.512) | 0 (0.512) | 5 | 0.996 |
| UMAP | 0 (0.218) | 0 (0.218) | 15 | 0.997 |
| This tool (without the truth) | 20 (0.019) | 20 (0.019) | - | 0.999 |

This tool said that no map can be trusted on 0 of 20 rolls, and trusted a wrong map on 0 of 20.

Good maps, and in brackets the median map error. A good map has a map error of at most 0.1. Both kinds of setting are chosen with the truth, except for this tool, which never sees it. A setting is a number of neighbours, or the perplexity for t-SNE. Neighbours kept: trustworthiness (1 is all), median, at the best setting for each roll.
