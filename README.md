# Frye-Analytics

## FTR rankings

`ftr_rankings.py` calculates weekly head-to-head adjustments and produces the
overall Top 20, mid-major Top 20, and full rankings ordered worst to best. The
rankings are
published at [FTR Rankings](https://jpfrye1014.github.io/Frye-Analytics/).

Install the Python dependencies (`numpy` and `pandas`), then run:

```sh
python ftr_rankings.py
```

## Updating the board

1. Download the [Torvik 2026–27 team-results CSV](https://barttorvik.com/2027_team_results.csv)
   and save it in the project folder as `2027_team_results.csv`.
2. Open the [NCAA NET rankings](https://www.ncaa.com/rankings/basketball-men/d1/ncaa-mens-basketball-net-rankings)
   and save the page as `2027_net_rankings.html` in the project folder. Use the
   complete page HTML so the script can read all Division I ranks.
3. Copy `games_template.csv` to `games.csv` and enter the games from the weekly
   H2H window. Use one row per team result, with `date`, `team`, `opponent`,
   `won`, `margin`, and `venue` columns. Enter `True` or `False` for `won`,
   the absolute point margin, and `H`, `A`, or `N` for venue. Team names should
   match Torvik's names when available. For the Frye Upset Index, add upcoming
   matchups through Sunday as separate rows: leave the result columns blank and
   fill `date`, `team_a`, `team_b`, `spread_a`, and `venue`. `spread_a` is the
   projected margin from team A's perspective (for example, `-4.5` means team A
   is favored by 4.5). `volatility_idx` is optional and defaults to `0.50`.
4. Run:

   ```sh
   python ftr_rankings.py
   ```

The baseline equally averages Torvik adjusted net efficiency (`adjoe - adjde`)
and the NCAA NET rank. Each is normalized across the Division I team list to a
0-25 FTR scale (strongest = 0, weakest = 25), then the script applies the H2H
modifiers and prints the overall Top 20, mid-major Top 20, full rankings from
worst to best, and a full conference ranking table. Teams are ranked within each
conference by
adjusted FTR. The mid-major board excludes ACC, Big Ten, Big 12, Big East,
Pac-12, and SEC teams, plus the explicitly excluded programs in
`ftr_rankings.py`. Each run also regenerates `site/index.html`.

The Frye Upset Index tab scores scheduled games using adjusted FTR closeness,
spread tightness, venue, and optional volatility. The initial midweek slate
includes games scheduled for today through Sunday in Eastern Time; Monday
updates cover the full Monday–Sunday week. It displays the 30 highest scores:
scores of 82+ are **Upset Alert**, 55–81.9 are
**On the Fences**, and scores below 55 are **Safe... For Now**. The underdog win
probability is a model estimate, not a betting line.
The schedule input may define a custom window of up to seven days; the board
uses the last scheduled date as its end date, allowing ranges such as Tuesday
through Monday.

Projected margins use the Torvik adjusted-net-efficiency difference multiplied
by the matchup's average adjusted tempo, plus a 3-point home-court adjustment.
They are model estimates, not sportsbook spreads. Games against non-Division I
opponents are omitted because those opponents have no Torvik rating.

The overall and mid-major Top 20 boards and full worst-to-best ranking show the
previous rank and movement from the last NET-based rankings page. The first
update starts a new baseline, so previous rank is `NR`; later updates read the
rankings from the existing `site/index.html`.
Positive movement means a team rose in the rankings, while negative movement
means it fell. Teams absent from the previous board are marked `NEW`.

The downloaded Torvik CSV, NCAA rankings HTML, and `games.csv` are local inputs
and are not tracked by Git. Update them weekly, then run the script and
commit/push the updated `site/index.html` to `main`. GitHub Actions deploys that
page to GitHub Pages; the input files are not published.

For the initial setup, select **GitHub Actions** as the source under the
repository's [Pages settings](https://github.com/jpfrye1014/Frye-Analytics/settings/pages).
Future pushes to `main` that update `site/index.html` deploy the refreshed
rankings automatically.
