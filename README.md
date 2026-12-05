# Frye-Analytics

## FTR rankings

`ftr_rankings.py` calculates weekly head-to-head adjustments and prints a ranked
Top 10 board from the sample team and game data.

Install the Python dependencies (`numpy` and `pandas`), then run:

```sh
python ftr_rankings.py
```

## Updating the sample data

Torvik's team-results CSV is available at
[barttorvik.com/2027_team_results.csv](https://barttorvik.com/2027_team_results.csv).
Use the season-ending year in the filename; for the 2026–27 season, that is
`2027`. If the browser displays the CSV as text, save the page with a `.csv`
extension.

The current script does not import this CSV or fetch game results. To update the
board, replace the sample `teams_data` and `past_week_games` values in
`ftr_rankings.py`. Team rows must provide `team`, `conf`, `record`, and
`ftr_base`; game rows must provide `team`, `opponent`, `won`, `margin`, and
`venue`. Convert source ratings to the model's lower-is-stronger `ftr_base`
scale before entering them.
