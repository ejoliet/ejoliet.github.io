# When a longer wait gives a better Roman color

I expected the shorter gap to win. Then I looked at the timestamps.

On November 9–10, 2026, the Nancy Grace Roman Space Telescope observed the bar of the Large Magellanic Cloud through eight filters. I wanted to know whether I could take a star’s brightness in F062, subtract its brightness in F146 and call the difference its color at that moment.

**Every one of the 93 repeated pointings put more than seven hours between those two filters.** That matters if the star changes brightness on the scale of hours. But the clock alone can be misleading.

## The extra 35 minutes

I took all 744 visits in the [commissioning log for program 1006](https://roman-docs.stsci.edu/roman-news-hub/roman-commissioning-datasets/photometric-and-astrometric-performance-datasets). The telescope swept through the filters twice. Within each pass, I paired each F062 exposure with the F146 exposure closest to it on the sky. The largest separation between reported field centers was just 0.014 arcseconds.

| Pass | Pointings | Median delay | Full range |
| --- | ---: | ---: | ---: |
| First | 49 | 7 h 54 min | 7 h 51–56 min |
| Second | 44 | 7 h 19 min | 7 h 16–21 min |

Imagine a star that repeats every two hours. Four cycles take eight hours. The first pass came back about **six minutes** short of four cycles. The second came back **41 minutes** short. The first pair could catch the star at nearly the same brightness even though the telescope waited longer.

![Observed start delays for 93 pairs and modeled color offsets for periods between 1.8 and 2.2 hours.](results/cadence.png)

*Each tick above represents one field pair. Below, the lines show the median worst-case color offset at each assumed period. The shaded regions cover the full range of pointings in each pass.*

## How much could the color move?

Take a star whose F146 magnitude follows a sine wave with a peak-to-peak range of 0.20 magnitudes. Keep the F062 measurement fixed. How different could the inferred color be from one taken entirely at the F062 epoch?

For a two-hour period, the median of the largest possible offsets is **0.032 magnitudes in pass one and 0.176 in pass two**. Those are model bounds over unknown starting phase. We haven’t measured a change in any individual star.

Change the period to 1.9 hours and the two bounds nearly coincide, at 0.094 and 0.091 magnitudes. The first pass loses its advantage. That sensitivity is why I’d keep both timestamps with every color in a variable-star catalog.

<!-- explorer -->

## Do the catalogs actually overlap?

I checked the first pair in each pass on one detector, WFI01. Across four [public Level 4 catalogs](https://spacetelescope.github.io/roman_notebooks/notebooks/data_discovery_and_access/data_discovery_and_access.html), 573,754 detection rows yielded **228,476 mutual nearest-neighbor pairs** within 0.10 arcseconds. Tightening the radius to 0.05 arcseconds retained 211,922. Requiring clean flags in both filters at the original radius retained 131,049.

Moving one catalog by two arcseconds in eight directions produced about 3,000 matches per field, compared with 108,015 and 120,461 at the original positions. The fields clearly overlap. Crowding can still produce mistaken matches. The counts include detections of all kinds and say nothing about how many stars vary.

## What I’d do with a real light curve

For a known periodic variable, use the actual observation times and a reliable period to calculate the phase difference. If the F146 light curve is well sampled, interpolate it to the F062 epoch and propagate the uncertainty. For irregular variables, label the color with its time gap. Even ignoring position, the closest F062 and F146 starts anywhere in this program were 3 hours and 6 minutes apart.

This is a result about the timing of one commissioning program. It tells us nothing about the precision of Roman’s photometry or the cadence of its future surveys.

## Methods and sources

The [Dataset Q visit table](https://roman-docs.stsci.edu/files/278176880/278176892/1/1796739027862/visits_Q.csv) lists one exposure per visit. I used UTC starts. For the two catalog pairs, switching to the midpoint between exposure start and end changed each delay by about three seconds. The ranges above describe the full set of matched pointings, so there’s no sampling error to estimate for this schedule.

For a sinusoidal F146 magnitude with peak-to-peak amplitude A, delay Δt and period P, the maximum absolute color offset at the F062 epoch is **A × |sin(π Δt / P)|**. I computed that separately for each pair before taking the median. A different light-curve shape, uncertain period or evolving signal changes the prediction.

The [analysis, tests and tables](README.md) include the inputs, control shifts and all 93 pairs. The Space Telescope Science Institute notes transient pointing offsets early in each exposure. Field centers alone cannot establish individual source matches.

Data credit goes to NASA’s Nancy Grace Roman Space Telescope, supported by the Science Mission Directorate, and to the Mikulski Archive for Space Telescopes at the Space Telescope Science Institute, operated by the Association of Universities for Research in Astronomy under NASA contract NAS5-26555. Commissioning program 1006, CAR-138. [Roman citation guidance](https://roman-docs.stsci.edu/roman-acknowledgements-and-citation-guidelines).
