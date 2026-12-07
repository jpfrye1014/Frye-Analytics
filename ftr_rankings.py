from datetime import datetime, timezone
from html import escape
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pandas as pd

ROAD_WIN_MULTIPLIER = 1.25
PAC12_MID_MAJOR_EXCLUSIONS = {"Gonzaga", "Oregon State", "Washington State"}
MID_MAJOR_EXCLUDED_CONFERENCES = {"ACC", "B10", "B12", "BE", "P12", "SEC"}
TORVIK_CSV = Path(__file__).with_name("2027_team_results.csv")
NET_RANKINGS_HTML = Path(__file__).with_name("2027_net_rankings.html")
GAMES_CSV = Path(__file__).with_name("games.csv")
SITE_PATH = Path(__file__).with_name("site") / "index.html"
PLAYER_STATS_HTML = Path(__file__).with_name("d1_player_stats_2026_12_06.csv.htm")
NET_TEAM_ALIASES = {
    "St. John's (NY)": "St. John's",
    "Southern California": "USC",
    "Miami (FL)": "Miami FL",
    "Ole Miss": "Mississippi",
    "UConn": "Connecticut",
    "South Fla.": "South Florida",
    "Miami (OH)": "Miami OH",
    "Western Ky.": "Western Kentucky",
    "NIU": "Northern Illinois",
    "Seattle U": "Seattle",
    "Sam Houston": "Sam Houston St.",
    "McNeese": "McNeese St.",
    "UNCW": "UNC Wilmington",
    "Central Ark.": "Central Arkansas",
    "UT Martin": "Tennessee Martin",
    "App State": "Appalachian St.",
    "SFA": "Stephen F. Austin",
    "Western Mich.": "Western Michigan",
    "Fla. Atlantic": "Florida Atlantic",
    "Lamar University": "Lamar",
    "A&M-Corpus Christi": "Texas A&M Corpus Chris",
    "Boston U.": "Boston University",
    "CSUN": "Cal St. Northridge",
    "N.C. A&T": "North Carolina A&T",
    "UIC": "Illinois Chicago",
    "Southern Ill.": "Southern Illinois",
    "Saint Mary's (CA)": "Saint Mary's",
    "CSU Bakersfield": "Cal St. Bakersfield",
    "ETSU": "East Tennessee St.",
    "Col. of Charleston": "Charleston",
    "Central Mich.": "Central Michigan",
    "Northern Ariz.": "Northern Arizona",
    "Western Caro.": "Western Carolina",
    "UTRGV": "UT Rio Grande Valley",
    "North Ala.": "North Alabama",
    "LMU (CA)": "Loyola Marymount",
    "FGCU": "Florida Gulf Coast",
    "Grambling": "Grambling St.",
    "Kansas City": "UMKC",
    "Charleston So.": "Charleston Southern",
    "FDU": "Fairleigh Dickinson",
    "Ga. Southern": "Georgia Southern",
    "Omaha": "Nebraska Omaha",
    "Eastern Ky.": "Eastern Kentucky",
    "Eastern Wash.": "Eastern Washington",
    "Southeastern La.": "Southeastern Louisiana",
    "UNI": "Northern Iowa",
    "SIUE": "SIU Edwardsville",
    "Northern Ky.": "Northern Kentucky",
    "Prairie View": "Prairie View A&M",
    "Central Conn. St.": "Central Connecticut",
    "Northern Colo.": "Northern Colorado",
    "Nicholls": "Nicholls St.",
    "California Baptist": "Cal Baptist",
    "Southern Ind.": "Southern Indiana",
    "Southeast Mo. St.": "Southeast Missouri St.",
    "Army West Point": "Army",
    "Mississippi Val.": "Mississippi Valley St.",
    "West Ga.": "West Georgia",
    "LSU New Orleans": "New Orleans",
    "N.C. Central": "North Carolina Central",
    "UIW": "Incarnate Word",
    "Southern U.": "Southern",
    "ULM": "Louisiana Monroe",
    "Western Ill.": "Western Illinois",
    "UAlbany": "Albany",
    "Eastern Ill.": "Eastern Illinois",
    "UMES": "Maryland Eastern Shore",
    "Loyola Maryland": "Loyola MD",
    "Alcorn": "Alcorn St.",
    "Ark.-Pine Bluff": "Arkansas Pine Bluff",
    "St. Thomas (MN)": "St. Thomas",
    "Queens (NC)": "Queens",
    "Bethune-Cookman": "Bethune Cookman",
    "Eastern Mich.": "Eastern Michigan",
    "Gardner-Webb": "Gardner Webb",
    "Middle Tenn.": "Middle Tennessee",
    "NC State": "N.C. State",
    "Southern Miss.": "Southern Miss",
}
PLAYER_MID_MAJOR_EXCLUDED_CONFERENCES = {
    "ACC", "B10", "B12", "BE", "SEC", "P12",
    "Big 12", "Big Ten", "Big East", "Pac-12",
}
PLAYER_MID_MAJOR_EXCLUDED_TEAMS = {
    "Gonzaga", "Oregon St.", "Oregon State", "Washington St.", "Washington State",
}


class HTMLTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self.table_sections: list[str | None] = []
        self.current_table: list[list[str]] | None = None
        self.current_row: list[str] | None = None
        self.current_cell: list[str] | None = None
        self.current_section: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "section":
            self.current_section = dict(attrs).get("id")
        elif tag == "table":
            self.current_table = []
            self.tables.append(self.current_table)
            self.table_sections.append(self.current_section)
        elif tag == "tr" and self.current_table is not None:
            self.current_row = []
        elif tag in {"td", "th"} and self.current_row is not None:
            self.current_cell = []

    def handle_data(self, data: str) -> None:
        if self.current_cell is not None:
            self.current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self.current_cell is not None:
            cell = " ".join(" ".join(self.current_cell).split())
            self.current_row.append(cell)
            self.current_cell = None
        elif tag == "tr" and self.current_row is not None:
            self.current_table.append(self.current_row)
            self.current_row = None
        elif tag == "table":
            self.current_table = None
        elif tag == "section":
            self.current_section = None


def load_torvik_player_stats(html_path: str | Path) -> pd.DataFrame:
    """Extract Torvik's player ratings table from a saved player-stat page."""
    parser = HTMLTableParser()
    parser.feed(Path(html_path).read_text(encoding="utf-8", errors="replace"))
    player_table = next(
        (
            table
            for table in parser.tables
            if any("PRPG!" in cell for row in table for cell in row)
        ),
        None,
    )
    if player_table is None:
        raise ValueError(f"{html_path} does not contain a Torvik PRPG! player table")

    players = []
    for row in player_table:
        if len(row) < 21 or not row[0].isdigit():
            continue
        try:
            players.append(
                {
                    "player": row[4],
                    "team": row[6],
                    "conf": row[7],
                    "gp": int(float(row[8])),
                    "min_pct": float(row[10]),
                    "prpg": float(row[11]),
                    "d_prpg": float(row[12]),
                    "bpm": float(row[13]),
                    "off_rtg": float(row[16]),
                    "def_rtg": float(row[17]),
                    "usg": float(row[18]),
                    "efg": float(row[19]),
                    "ts": float(row[20]),
                }
            )
        except ValueError as error:
            raise ValueError(f"Could not parse a Torvik player row in {html_path}: {row[4]}") from error

    if not players:
        raise ValueError(f"{html_path} contains no parseable Torvik player rows")
    return pd.DataFrame(players)


def load_ncaa_net_rankings(html_path: str | Path) -> pd.DataFrame:
    """Extract the NCAA NET team ranks from a saved rankings page."""
    parser = HTMLTableParser()
    parser.feed(Path(html_path).read_text(encoding="utf-8", errors="replace"))
    ranking_table = next(
        (
            table
            for table in parser.tables
            if table and len(table[0]) >= 2 and table[0][:2] == ["Rank", "School"]
        ),
        None,
    )
    if ranking_table is None:
        raise ValueError(f"{html_path} does not contain an NCAA NET rankings table")

    teams = []
    for row in ranking_table[1:]:
        if len(row) < 2 or not row[0].isdigit():
            continue
        teams.append(
            {
                "team": NET_TEAM_ALIASES.get(row[1], row[1]).strip(),
                "net_rank": int(row[0]),
            }
        )

    rankings = pd.DataFrame(teams)
    if rankings.empty:
        raise ValueError(f"{html_path} contains no parseable NCAA NET rankings")
    if rankings["team"].eq("").any():
        raise ValueError(f"{html_path} contains blank team names in the NET rankings")
    if rankings["team"].duplicated().any() or rankings["net_rank"].duplicated().any():
        raise ValueError(f"{html_path} contains duplicate NCAA NET teams or ranks")
    if set(rankings["net_rank"]) != set(range(1, len(rankings) + 1)):
        raise ValueError(f"{html_path} NET ranks must be consecutive integers starting at 1")
    return rankings


def load_previous_board_ranks(
    html_path: str | Path,
) -> dict[str, dict[str, int]] | None:
    """Read previous board ranks when the saved page has rank-history columns."""
    path = Path(html_path)
    if not path.exists():
        return None

    parser = HTMLTableParser()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    board_tables = {
        section: table
        for section, table in zip(parser.table_sections, parser.tables)
        if section in {"overall", "mid-major", "bottom"}
    }
    if not board_tables:
        return None
    if set(board_tables) != {"overall", "mid-major", "bottom"}:
        raise ValueError(f"{html_path} is missing one or more previous ranking boards")

    has_history = ["previous_rank" in table[0] for table in board_tables.values()]
    if not any(has_history):
        return None
    if not all(has_history):
        raise ValueError(f"{html_path} has incomplete previous-rank columns")

    previous_ranks: dict[str, dict[str, int]] = {}
    for section, table in board_tables.items():
        headers = table[0]
        if "rank" not in headers or "team" not in headers:
            raise ValueError(f"{html_path} has an invalid {section} ranking table")
        rank_index = headers.index("rank")
        team_index = headers.index("team")
        board_ranks: dict[str, int] = {}
        for row in table[1:]:
            if len(row) <= max(rank_index, team_index):
                raise ValueError(f"{html_path} has a malformed {section} ranking row")
            team = row[team_index].strip()
            try:
                rank = int(row[rank_index])
            except ValueError as error:
                raise ValueError(
                    f"{html_path} has an invalid rank in the {section} board"
                ) from error
            if not team or team in board_ranks:
                raise ValueError(f"{html_path} has a blank or duplicate team in {section}")
            board_ranks[team] = rank
        previous_ranks[section] = board_ranks
    return previous_ranks


def add_rank_movement(
    board: pd.DataFrame,
    previous_ranks: dict[str, int] | None,
) -> pd.DataFrame:
    """Add prior board rank and movement, with positive movement indicating a rise."""
    result = board.copy()
    prior = result["team"].map(previous_ranks or {})
    if previous_ranks is None:
        result.insert(1, "previous_rank", "NR")
        result.insert(2, "movement", "--")
        return result

    previous_rank = prior.map(lambda rank: int(rank) if pd.notna(rank) else "NR")
    movement = [
        "NEW" if pd.isna(previous) else f"{int(previous) - int(current):+d}"
        for current, previous in zip(result["rank"], prior)
    ]
    result.insert(1, "previous_rank", previous_rank)
    result.insert(2, "movement", movement)
    return result


def build_torvik_player_boards(
    players_df: pd.DataFrame,
    top_n: int = 20,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rank players by Torvik PRPG!, using BPM and minutes as tie-breakers."""
    qualified = players_df[
        (players_df["gp"] >= 7) & (players_df["min_pct"] >= 50.0)
    ].copy()

    def ranked(board: pd.DataFrame) -> pd.DataFrame:
        board = board.sort_values(
            ["prpg", "bpm", "min_pct", "player"],
            ascending=[False, False, False, True],
        ).reset_index(drop=True)
        board.insert(0, "rank", board.index + 1)
        return board.head(top_n)

    overall = ranked(qualified)
    mid_major = qualified[
        ~qualified["conf"].isin(PLAYER_MID_MAJOR_EXCLUDED_CONFERENCES)
        & ~qualified["team"].isin(PLAYER_MID_MAJOR_EXCLUDED_TEAMS)
    ].copy()
    return overall, ranked(mid_major)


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


def load_torvik_teams(
    csv_path: str | Path,
    net_html_path: str | Path = NET_RANKINGS_HTML,
) -> pd.DataFrame:
    """Blend normalized Torvik adjusted net efficiency and NCAA NET rank scores."""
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

    net_rankings = load_ncaa_net_rankings(net_html_path)
    missing_net = set(source["team"]) - set(net_rankings["team"])
    extra_net = set(net_rankings["team"]) - set(source["team"])
    if missing_net or extra_net:
        details = []
        if missing_net:
            details.append(f"missing NET ranks for: {', '.join(sorted(missing_net)[:10])}")
        if extra_net:
            details.append(f"teams not in Torvik CSV: {', '.join(sorted(extra_net)[:10])}")
        raise ValueError(f"{net_html_path} team list does not match {csv_path}; {'; '.join(details)}")
    source = source.merge(net_rankings, on="team", how="left", validate="one_to_one")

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
    teams["torvik_ftr"] = (25.0 * (adj_net.max() - adj_net) / net_range).round(2)
    net_rank_range = int(source["net_rank"].max() - source["net_rank"].min())
    if net_rank_range == 0:
        raise ValueError(f"{net_html_path} NET rankings have no rank range")
    teams["net_rank"] = source["net_rank"]
    teams["net_ftr"] = (
        25.0 * (source["net_rank"] - source["net_rank"].min()) / net_rank_range
    ).round(2)
    teams["ftr_base"] = ((teams["torvik_ftr"] + teams["net_ftr"]) / 2.0).round(2)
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
    conference_order = board.sort_values(
        ["conf", "ftr_adj", "team"],
        ascending=[True, True, True],
    )
    board["conference_rank"] = (
        conference_order.groupby("conf", sort=False).cumcount().add(1).sort_index()
    )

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
    board.insert(3, "conference_rank", board.pop("conference_rank"))
    return board.head(top_n)


def build_ftr_boards(
    teams_df: pd.DataFrame,
    games_df: pd.DataFrame,
    top_n: int = 20,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    full_board = update_ftr_top20(teams_df, games_df, top_n=len(teams_df))
    overall_top = full_board.head(top_n)
    mid_major_top = update_ftr_top20(
        teams_df,
        games_df,
        top_n=top_n,
        mid_major_only=True,
    )
    bottom = full_board.tail(top_n).iloc[::-1].copy()
    conference_rankings = full_board.sort_values(
        ["conf", "conference_rank", "team"]
    ).reset_index(drop=True)
    return overall_top, mid_major_top, bottom, conference_rankings


def write_static_site(
    overall_top: pd.DataFrame,
    mid_major_top: pd.DataFrame,
    bottom: pd.DataFrame,
    games_df: pd.DataFrame,
    output_path: Path = SITE_PATH,
    player_boards: tuple[pd.DataFrame, pd.DataFrame] | None = None,
    player_source_count: int | None = None,
    *,
    conference_rankings: pd.DataFrame,
    has_previous_rankings: bool,
) -> None:
    if "date" in games_df and not games_df.empty:
        game_window = escape(f"{games_df['date'].min()} to {games_df['date'].max()}")
    else:
        game_window = "weekly results provided"

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if has_previous_rankings:
        rank_note = (
            "Previous rank is from the last NET-based board. Positive movement means "
            "a rise; negative movement means a fall. NR means not ranked on that board."
        )
    else:
        rank_note = (
            "First NET-based tracking update: previous rank is NR. The next update will "
            "show movement from these rankings."
        )

    def table_html(board: pd.DataFrame) -> str:
        return board.to_html(
            index=False,
            border=0,
            classes="ranking-table",
            escape=True,
            float_format=lambda value: f"{value:.2f}",
        )

    player_nav = ""
    player_sections = ""
    if player_boards is not None:
        overall_players, mid_major_players = player_boards
        player_nav = (
            '      <a href="#player-overall">Player Top 20</a>\n'
            '      <a href="#player-mid-major">Mid-Major Player Top 20</a>'
        )
        completeness_note = ""
        if len(mid_major_players) < 20:
            source_count = player_source_count or len(mid_major_players)
            completeness_note = (
                '<p class="meta">Only '
                f"{len(mid_major_players)} eligible mid-major players were found among "
                f"the {source_count} player rows in this Torvik snapshot; the list is incomplete.</p>"
            )
        player_sections = f"""
        <section id="player-overall">
      <h2>Player Top 20</h2>
      <p class="meta">Ranked by Torvik PRPG!; BPM, minutes share, and player name break ties.</p>
      <div class="table-wrap">{table_html(overall_players)}</div>
        </section>
        <section id="player-mid-major">
      <h2>Mid-Major Player Top 20</h2>
      {completeness_note}
      <div class="table-wrap">{table_html(mid_major_players)}</div>
        </section>
"""
    conference_section = f"""
    <section id="conferences">
      <h2>Conference Rankings</h2>
      <p class="meta">All teams ranked within their conference by adjusted FTR. Overall rank is also shown.</p>
      <div class="table-wrap">{table_html(conference_rankings)}</div>
    </section>
"""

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
        <p>Lower adjusted FTR scores indicate stronger team standing. Higher Torvik PRPG! scores indicate stronger player standing.</p>
  </header>
  <main>
    <p class="meta">Generated {generated_at} | H2H results: {game_window}</p>
    <p class="meta">{rank_note}</p>
    <nav>
{player_nav}
      <a href="#overall">Overall Top 20</a>
      <a href="#mid-major">Mid-Major Top 20</a>
      <a href="#bottom">Bottom 20</a>
      <a href="#conferences">Conference Rankings</a>
    </nav>
{player_sections}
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
{conference_section}
    <footer>
      Baseline averages Torvik adjusted net efficiency and NCAA NET rank, each
      normalized across Division I to a 0-25 scale. Lower scores are stronger.
            Head-to-head adjustments use the weekly game results supplied to the model.
            Player boards use Torvik PRPG! rankings and exclude the specified high-major
            conferences and programs from the mid-major list.
    </footer>
  </main>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    teams_data = load_torvik_teams(TORVIK_CSV, NET_RANKINGS_HTML)
    past_week_games = load_games(GAMES_CSV)
    overall_top, mid_major_top, bottom_20, conference_rankings = build_ftr_boards(
        teams_data,
        past_week_games,
    )
    previous_rankings = load_previous_board_ranks(SITE_PATH)
    overall_top = add_rank_movement(
        overall_top,
        None if previous_rankings is None else previous_rankings["overall"],
    )
    mid_major_top = add_rank_movement(
        mid_major_top,
        None if previous_rankings is None else previous_rankings["mid-major"],
    )
    bottom_20 = add_rank_movement(
        bottom_20,
        None if previous_rankings is None else previous_rankings["bottom"],
    )
    player_data = load_torvik_player_stats(PLAYER_STATS_HTML)
    overall_players, mid_major_players = build_torvik_player_boards(player_data)
    write_static_site(
        overall_top,
        mid_major_top,
        bottom_20,
        past_week_games,
        player_boards=(overall_players, mid_major_players),
        player_source_count=len(player_data),
        conference_rankings=conference_rankings,
        has_previous_rankings=previous_rankings is not None,
    )

    print("Overall Top 20")
    print(overall_top.to_string(index=False))
    print("\nMid-Major Top 20")
    print(mid_major_top.to_string(index=False))
    print("\nBottom 20")
    print(bottom_20.to_string(index=False))
    print("\nPlayer Top 20 (Torvik PRPG!)")
    print(overall_players.to_string(index=False))
    print("\nMid-Major Player Top 20")
    print(mid_major_players.to_string(index=False))
    if len(mid_major_players) < 20:
        print(
            f"\nOnly {len(mid_major_players)} eligible mid-major players were found "
            f"among {len(player_data)} Torvik player rows."
        )
    print(f"\nWebsite generated at {SITE_PATH}")
