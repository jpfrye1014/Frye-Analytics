from pathlib import Path

import numpy as np
import pandas as pd

ROAD_WIN_MULTIPLIER = 1.25
PAC12_MID_MAJOR_EXCLUSIONS = {"Gonzaga", "Oregon State", "Washington State"}
MID_MAJOR_EXCLUDED_CONFERENCES = {"ACC", "B10", "B12", "BE", "P12", "SEC"}
TORVIK_CSV = Path(__file__).with_name("2027_team_results.csv")
GAMES_CSV = Path(__file__).with_name("games.csv")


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


if __name__ == "__main__":
    teams_data = load_torvik_teams(TORVIK_CSV)
    past_week_games = load_games(GAMES_CSV)
    full_board = update_ftr_top20(teams_data, past_week_games, top_n=len(teams_data))
    mid_major_top_20 = update_ftr_top20(
        teams_data,
        past_week_games,
        top_n=20,
        mid_major_only=True,
    )
    bottom_20 = full_board.tail(20).iloc[::-1]

    print("Overall Top 20")
    print(full_board.head(20).to_string(index=False))
    print("\nMid-Major Top 20")
    print(mid_major_top_20.to_string(index=False))
    print("\nBottom 20")
    print(bottom_20.to_string(index=False))
