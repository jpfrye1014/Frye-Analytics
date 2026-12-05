from datetime import datetime, timezone
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd

ROAD_WIN_MULTIPLIER = 1.25
PAC12_MID_MAJOR_EXCLUSIONS = {"Gonzaga", "Oregon State", "Washington State"}
MID_MAJOR_EXCLUDED_CONFERENCES = {"ACC", "B10", "B12", "BE", "P12", "SEC"}
TORVIK_CSV = Path(__file__).with_name("2027_team_results.csv")
GAMES_CSV = Path(__file__).with_name("games.csv")
SITE_PATH = Path(__file__).with_name("site") / "index.html"


def calc_h2h_delta(
    won: bool,
    opp_ftr: float,
    margin: int,
    venue: str = "N",
    base_weight: float = 0.25,
) -> float:
    """
    Calculate a single game's head-to-head modifier (H2H_mod) on the FTR scale.
    Negative deltas improve (lower) FTR_adj; positive deltas penalize (raise) FTR_adj.
    `venue`: 'H' (home), 'A' (true road/away), or 'N' (neutral).
    """
    opponent_quality = max(0.25, (25.0 - opp_ftr) / 15.0)
    margin_scale = np.clip(abs(margin) / 10.0, 0.50, 2.00)
    delta = base_weight * opponent_quality * margin_scale

    if won:
        if venue.upper() == "A":
            delta *= ROAD_WIN_MULTIPLIER
        return -round(float(delta), 2)

    # Dampen loss penalty slightly against top-tier opponents
    loss_dampener = 0.65 if opp_ftr <= 10.0 else 0.85
    return round(float(delta * loss_dampener), 2)


def load_torvik_teams(csv_path: str | Path) -> pd.DataFrame:
    """Load Torvik team results and map adjusted efficiency margin to FTR_base 0-25."""
    source = pd.read_csv(csv_path)
    required = {"team", "conf", "record", "adjoe", "adjde"}
    missing = required - set(source.columns)
    if missing:
        raise ValueError(f"{csv_path} is missing required columns: {', '.join(sorted(missing))}")
    source["team"] = source["team"].astype("string").str.strip()
    if source.empty or source["team"].isna().any() or source["team"].eq("").any():
        raise ValueError(f"{csv_path} must contain team rows with team names")
    if source["team"].duplicated().any():
        raise ValueError(f"{csv_path} contains duplicate team names")

    for column in ("adjoe", "adjde"):
        source[column] = pd.to_numeric(source[column], errors="raise")
    if source[["adjoe", "adjde"]].isna().any().any():
        raise ValueError(f"{csv_path} contains missing adjusted efficiency ratings")

    adj_net = source["adjoe"] - source["adjde"]
    if not np.isfinite(adj_net.to_numpy()).all():
        raise ValueError(f"{csv_path} contains invalid adjusted efficiency ratings")
    net_range = float(adj_net.max() - adj_net.min())
    if net_range == 0:
        raise ValueError(f"{csv_path} adjusted efficiency ratings have no range")

    teams = source[["team", "conf", "record"]].copy()
    teams["ftr_base"] = (25.0 * (adj_net.max() - adj_net) / net_range).round(2)
    return teams


def load_games(csv_path: str | Path) -> pd.DataFrame:
    """Load game results with one row per team result."""
    games = pd.read_csv(csv_path)
    required = {"team", "opponent", "won", "margin", "venue"}
    missing = required - set(games.columns)
    if missing:
        raise ValueError(f"{csv_path} is missing required columns: {', '.join(sorted(missing))}")
    if games.empty:
        raise ValueError(f"{csv_path} contains no game rows; add results from the weekly H2H window")
    if games[list(required)].isna().any().any():
        raise ValueError(f"{csv_path} contains missing game values")

    games["team"] = games["team"].astype(str).str.strip()
    games["opponent"] = games["opponent"].astype(str).str.strip()
    if games["team"].eq("").any() or games["opponent"].eq("").any():
        raise ValueError(f"{csv_path} contains blank team names")

    def parse_result(value: object) -> bool:
        result = str(value).strip().lower()
        if result in {"true", "1", "w", "win"}:
            return True
        if result in {"false", "0", "l", "loss"}:
            return False
        raise ValueError(f"Unrecognized game result: {value!r}; use True/False or W/L")

    games["won"] = games["won"].map(parse_result)
    margins = pd.to_numeric(games["margin"], errors="raise")
    if (margins % 1 != 0).any():
        raise ValueError(f"{csv_path} margins must be whole numbers")
    games["margin"] = margins.astype(int)
    games["venue"] = games["venue"].astype(str).str.strip().str.upper()
    invalid_venues = set(games["venue"]) - {"H", "A", "N"}
    if invalid_venues:
        raise ValueError(
            f"{csv_path} has invalid venues: {', '.join(sorted(invalid_venues))}; use H, A, or N"
        )
    return games


def update_ftr_top20(
    teams_df: pd.DataFrame,
    games_df: pd.DataFrame,
    top_n: int = 20,
    mid_major_only: bool = False,
) -> pd.DataFrame:
    """
    Apply past-week head-to-head results (`games_df`) to baseline team ratings (`teams_df`)
    and return the sorted Top N board.

    `teams_df` columns: ['team', 'conf', 'record', 'ftr_base']
    `games_df` columns: ['team', 'opponent', 'won', 'margin', 'venue']
    """
    board = teams_df.copy()
    ftr_map = dict(zip(board["team"], board["ftr_base"]))
    weekly_h2h = {team: 0.0 for team in board["team"]}

    for _, game in games_df.iterrows():
        team = game["team"]
        if team not in weekly_h2h:
            continue

        opp_ftr = float(ftr_map.get(game["opponent"], 18.0))
        delta = calc_h2h_delta(
            won=bool(game["won"]),
            opp_ftr=opp_ftr,
            margin=int(game["margin"]),
            venue=str(game["venue"]),
        )
        weekly_h2h[team] = round(weekly_h2h[team] + delta, 2)

    board["h2h_mod"] = board["team"].map(weekly_h2h)
    board["ftr_adj"] = (board["ftr_base"] + board["h2h_mod"]).round(2)

    if mid_major_only:
        board = board[
            ~board["conf"].isin(MID_MAJOR_EXCLUDED_CONFERENCES)
            & ~board["team"].isin(PAC12_MID_MAJOR_EXCLUSIONS)
        ].copy()

    board = (
        board.sort_values(["ftr_adj", "team"], ascending=[True, True])
        .reset_index(drop=True)
    )
    board.insert(0, "rank", board.index + 1)
    return board.head(top_n)


def build_ftr_boards(
    teams_df: pd.DataFrame,
    games_df: pd.DataFrame,
    top_n: int = 20,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    full_board = update_ftr_top20(teams_df, games_df, top_n=len(teams_df))
    overall_top = full_board.head(top_n)
    mid_major_top = update_ftr_top20(
        teams_df,
        games_df,
        top_n=top_n,
        mid_major_only=True,
    )
    bottom = full_board.tail(top_n).iloc[::-1].copy()
    return overall_top, mid_major_top, bottom


def write_static_site(
    overall_top: pd.DataFrame,
    mid_major_top: pd.DataFrame,
    bottom: pd.DataFrame,
    games_df: pd.DataFrame,
    output_path: Path = SITE_PATH,
) -> None:
    if "date" in games_df and not games_df.empty:
        game_window = escape(f"{games_df['date'].min()} to {games_df['date'].max()}")
    else:
        game_window = "weekly results provided"

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def table_html(board: pd.DataFrame) -> str:
        return board.to_html(
            index=False,
            border=0,
            classes="ranking-table",
            escape=True,
            float_format=lambda value: f"{value:.2f}",
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Frye Analytics | FTR Rankings</title>
  <style>
    :root {{ color-scheme: light; font-family: system-ui, sans-serif; }}
    body {{ margin: 0; background: #f3f5f8; color: #172033; }}
    header {{ padding: 2rem max(1rem, calc((100% - 1100px) / 2)); background: #152849; color: white; }}
    header p {{ margin-bottom: 0; color: #d7e3f4; }}
    main {{ max-width: 1100px; margin: 0 auto; padding: 1.5rem 1rem 3rem; }}
    nav {{ display: flex; flex-wrap: wrap; gap: 1rem; margin-bottom: 1.5rem; }}
    a {{ color: #1457a6; }}
    section {{ margin: 1.5rem 0 2rem; }}
    .table-wrap {{ overflow-x: auto; background: white; border-radius: 0.6rem; box-shadow: 0 2px 8px #17203314; }}
    table {{ border-collapse: collapse; width: 100%; min-width: 700px; }}
    th, td {{ padding: 0.65rem 0.8rem; border-bottom: 1px solid #e4e9f0; text-align: left; white-space: nowrap; }}
    th {{ background: #eaf0f7; }}
    td:nth-last-child(-n+3), th:nth-last-child(-n+3) {{ text-align: right; }}
    .meta {{ color: #536176; font-size: 0.92rem; }}
    footer {{ margin-top: 2rem; color: #536176; font-size: 0.9rem; }}
  </style>
</head>
<body>
  <header>
    <h1>Frye Analytics FTR Rankings</h1>
    <p>Lower adjusted FTR scores indicate stronger composite standing.</p>
  </header>
  <main>
    <p class="meta">Generated {generated_at} | H2H results: {game_window}</p>
    <nav>
      <a href="#overall">Overall Top 20</a>
      <a href="#mid-major">Mid-Major Top 20</a>
      <a href="#bottom">Bottom 20</a>
    </nav>
    <section id="overall">
      <h2>Overall Top 20</h2>
      <div class="table-wrap">{table_html(overall_top)}</div>
    </section>
    <section id="mid-major">
      <h2>Mid-Major Top 20</h2>
      <p class="meta">Excludes ACC, Big Ten, Big 12, Big East, Pac-12, and SEC teams.</p>
      <div class="table-wrap">{table_html(mid_major_top)}</div>
    </section>
    <section id="bottom">
      <h2>Bottom 20</h2>
      <div class="table-wrap">{table_html(bottom)}</div>
    </section>
    <footer>
      Baseline uses Torvik adjusted offensive efficiency minus adjusted defensive
      efficiency, normalized across the supplied team list to a 0-25 scale.
      Head-to-head adjustments use the weekly game results supplied to the model.
    </footer>
  </main>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    teams_data = load_torvik_teams(TORVIK_CSV)
    past_week_games = load_games(GAMES_CSV)
    overall_top, mid_major_top, bottom_20 = build_ftr_boards(teams_data, past_week_games)
    write_static_site(overall_top, mid_major_top, bottom_20, past_week_games)

    print("Overall Top 20")
    print(overall_top.to_string(index=False))
    print("\nMid-Major Top 20")
    print(mid_major_top.to_string(index=False))
    print("\nBottom 20")
    print(bottom_20.to_string(index=False))
    print(f"\nWebsite generated at {SITE_PATH}")
