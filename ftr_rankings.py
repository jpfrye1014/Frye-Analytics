import numpy as np
import pandas as pd

ROAD_WIN_MULTIPLIER = 1.25
PAC12_MID_MAJOR_EXCLUSIONS = {"Gonzaga", "Oregon State", "Washington State"}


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
        board = board[~board["team"].isin(PAC12_MID_MAJOR_EXCLUSIONS)].copy()

    board = (
        board.sort_values(["ftr_adj", "team"], ascending=[True, True])
        .reset_index(drop=True)
    )
    board.insert(0, "rank", board.index + 1)
    return board.head(top_n)


if __name__ == "__main__":
    teams_data = pd.DataFrame([
        {"team": "Houston", "conf": "Big 12", "record": "8-0", "ftr_base": 0.65},
        {"team": "Florida", "conf": "SEC", "record": "7-1", "ftr_base": 1.68},
        {"team": "Arizona", "conf": "Big 12", "record": "7-1", "ftr_base": 2.72},
        {"team": "Virginia", "conf": "ACC", "record": "9-0", "ftr_base": 8.80},
        {"team": "Louisville", "conf": "ACC", "record": "7-1", "ftr_base": 11.35},
        {"team": "Duke", "conf": "ACC", "record": "5-2", "ftr_base": 3.35},
        {"team": "Kansas", "conf": "Big 12", "record": "7-1", "ftr_base": 2.99},
        {"team": "Michigan St.", "conf": "Big Ten", "record": "6-1", "ftr_base": 2.87},
        {"team": "Texas", "conf": "SEC", "record": "8-0", "ftr_base": 9.20},
        {"team": "Illinois", "conf": "Big Ten", "record": "7-1", "ftr_base": 4.90},
    ])

    past_week_games = pd.DataFrame([
        {"team": "Houston", "opponent": "Queens", "won": True, "margin": 35, "venue": "H"},
        {"team": "Arizona", "opponent": "Ole Miss", "won": True, "margin": 11, "venue": "N"},
        {"team": "Virginia", "opponent": "Marquette", "won": True, "margin": 6, "venue": "N"},
        {"team": "Virginia", "opponent": "Xavier", "won": True, "margin": 12, "venue": "N"},
        {"team": "Louisville", "opponent": "St. John's", "won": True, "margin": 3, "venue": "N"},
        {"team": "Duke", "opponent": "UConn", "won": True, "margin": 14, "venue": "N"},
        {"team": "Texas", "opponent": "Saint Mary's", "won": True, "margin": 3, "venue": "N"},
        {"team": "Illinois", "opponent": "Winthrop", "won": True, "margin": 50, "venue": "H"},
    ])

    updated_top_10 = update_ftr_top20(teams_data, past_week_games, top_n=10)
    print(updated_top_10.to_string(index=False))
