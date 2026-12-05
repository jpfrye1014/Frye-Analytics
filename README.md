# Frye-Analytics

## FTR rankings

`ftr_rankings.py` calculates weekly head-to-head adjustments and produces the
overall Top 20, mid-major Top 20, and bottom 20 boards. The rankings are
published at [FTR Rankings](https://jpfrye1014.github.io/Frye-Analytics/).

Install the Python dependencies (`numpy` and `pandas`), then run:

```sh
python ftr_rankings.py
```

## Updating the board

1. Download the [Torvik 2026–27 team-results CSV](https://barttorvik.com/2027_team_results.csv)
   and save it in the project folder as `2027_team_results.csv`.
2. Copy `games_template.csv` to `games.csv` and enter the games from the weekly
   H2H window. Use one row per team result, with `date`, `team`, `opponent`,
   `won`, `margin`, and `venue` columns. Enter `True` or `False` for `won`,
   the absolute point margin, and `H`, `A`, or `N` for venue. Team names should
   match Torvik's names when available.
3. Run:

   ```sh
   python ftr_rankings.py
   ```

The script derives adjusted net efficiency as `adjoe - adjde` and maps the
full Torvik team list linearly onto the model's 0-25 FTR scale (strongest = 0,
weakest = 25). It then applies the H2H modifiers and prints the overall Top 20,
mid-major Top 20, and bottom 20. The mid-major board excludes ACC, Big Ten,
Big 12, Big East, Pac-12, and SEC teams, plus the explicitly excluded programs
in `ftr_rankings.py`. Each run also regenerates `site/index.html`.

The two downloaded/updated input files are local data and are not tracked by
Git. Replace the Torvik CSV and update `games.csv`, then run the script and
commit/push the updated `site/index.html` to `main`. GitHub Actions deploys that
page to GitHub Pages; the input CSVs are not published.

For the initial setup, select **GitHub Actions** as the source under the
repository's [Pages settings](https://github.com/jpfrye1014/Frye-Analytics/settings/pages).
Future pushes to `main` that update `site/index.html` deploy the refreshed
rankings automatically.
