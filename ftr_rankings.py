from datetime import date, datetime, timedelta, timezone
from html import escape
from html.parser import HTMLParser
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import re
import urllib.request

import numpy as np
import pandas as pd

ROAD_WIN_MULTIPLIER = 1.25
PAC12_MID_MAJOR_EXCLUSIONS = {"Gonzaga", "Oregon State", "Washington State"}
MID_MAJOR_EXCLUDED_CONFERENCES = {"ACC", "B10", "B12", "BE", "P12", "SEC"}
TORVIK_CSV = Path(__file__).with_name("2027_team_results.csv")
NET_RANKINGS_HTML = Path(__file__).with_name("2027_net_rankings.html")
GAMES_CSV = Path(__file__).with_name("games.csv")
SITE_PATH = Path(__file__).with_name("site") / "index.html"
MESSAGE_BOARD_URL = "https://github.com/jpfrye1014/Frye-Analytics/issues"
VISITOR_BADGE_URL = (
    "https://visitor-badge.laobi.icu/badge?page_id=jpfrye1014.Frye-Analytics"
    "&amp;left_text=visitors&amp;left_color=555&amp;right_color=3a8d52"
)
ESPN_TEAM_API_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/teams?limit=1000"
)
TORVIK_TEAM_ALIASES = {
    "Miami FL": "Miami",
    "Iowa St.": "Iowa State",
    "Connecticut": "UConn",
    "Utah St.": "Utah State",
    "Mississippi": "Ole Miss",
    "Ohio St.": "Ohio State",
    "Pittsburgh": "Pitt",
    "Seattle": "Seattle U",
    "McNeese St.": "McNeese",
    "Penn St.": "Penn State",
    "Sam Houston St.": "Sam Houston",
    "Illinois Chicago": "UIC",
    "Appalachian St.": "App State",
    "Kent St.": "Kent State",
    "Cal St. Fullerton": "Cal State Fullerton",
    "San Jose St.": "San Jose State",
    "Texas A&M Corpus Chris": "Texas A&M-Corpus Christi",
    "East Tennessee St.": "East Tennessee State",
    "Cal St. Northridge": "CSUN",
    "South Dakota St.": "South Dakota State",
    "Tennessee Martin": "UT Martin",
    "North Dakota St.": "North Dakota State",
    "Jacksonville St.": "Jacksonville State",
    "Cal St. Bakersfield": "Cal State Bakersfield",
    "UMKC": "Kansas City",
    "Northwestern St.": "Northwestern State",
    "Southeastern Louisiana": "Southeastern Louisiana",
    "Nebraska Omaha": "Omaha",
    "Cal Baptist": "California Baptist",
    "Grambling St.": "Grambling",
    "Southeast Missouri St.": "Southeast Missouri State",
    "New Orleans": "LSU New Orleans",
    "Ball St.": "Ball State",
    "Louisiana Monroe": "UL Monroe",
    "South Carolina St.": "South Carolina State",
    "Nicholls St.": "Nicholls",
    "Mississippi Valley St.": "Mississippi Valley State",
    "Albany": "UAlbany",
    "USC Upstate": "South Carolina Upstate",
}
JOSH_FRYE_TOP_10_GAMES = (
    ("Utah State", 101, "George Washington", 88, False, "George Washington 78–Utah State 68"),
    ("Duke", 86, "Texas Tech", 79, False, "Duke 68–Texas Tech 48"),
    ("Georgetown", 68, "UConn", 65, True, ""),
    ("Ohio State", 79, "MVSU", 63, False, ""),
    ("Providence", 80, "Villanova", 79, True, ""),
    ("UCSB", 77, "Fresno State", 62, False, ""),
    ("Georgia Tech", 71, "Longwood", 69, True, ""),
    ("SMU", 80, "Oklahoma", 69, False, ""),
    ("Oregon State", 92, "Santa Clara", 85, False, ""),
    ("Seton Hall", 100, "St. John's", 97, True, ""),
)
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


def normalize_team_name(team: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(team).lower())


@lru_cache(maxsize=1)
def load_espn_team_logo_urls() -> dict[str, str]:
    """Load ESPN college-basketball logo URLs by normalized team name."""
    try:
        with urllib.request.urlopen(ESPN_TEAM_API_URL, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, json.JSONDecodeError, TimeoutError):
        return {}

    logo_urls: dict[str, str] = {}
    teams = payload.get("sports", [{}])[0].get("leagues", [{}])[0].get("teams", [])
    for team_entry in teams:
        team = team_entry.get("team", {})
        logos = team.get("logos", [])
        logo_url = next(
            (
                logo.get("href")
                for logo in logos
                if logo.get("href") and set(logo.get("rel", [])) >= {"full", "default"}
            ),
            logos[0].get("href") if logos else None,
        )
        if not logo_url:
            continue
        for field in ("location", "displayName", "name", "shortDisplayName", "abbreviation"):
            value = team.get(field)
            if value:
                logo_urls.setdefault(normalize_team_name(value), logo_url)

    for torvik_name, espn_name in TORVIK_TEAM_ALIASES.items():
        espn_key = normalize_team_name(espn_name)
        torvik_key = normalize_team_name(torvik_name)
        if espn_key in logo_urls:
            logo_urls.setdefault(torvik_key, logo_urls[espn_key])
    return logo_urls


def team_logo_markup(team: object, logo_urls: dict[str, str]) -> str:
    """Return escaped team text with an optional adjacent ESPN logo."""
    team_text = str(team)
    alias_key = normalize_team_name(team_text)
    logo_url = logo_urls.get(alias_key)

    if logo_url is None:
        score_suffix = re.search(r"\s+\d+$", team_text)
        if score_suffix:
            alias_key = normalize_team_name(team_text[: score_suffix.start()])
            logo_url = logo_urls.get(alias_key)
    if logo_url is None:
        return escape(team_text)

    return (
        '<span class="team-cell">'
        f'<img class="team-logo" src="{escape(logo_url, quote=True)}" '
        'alt="" loading="lazy" width="24" height="24">'
        f'<span>{escape(team_text)}</span></span>'
    )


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
    current_game_window: tuple[str, str] | None = None,
) -> dict[str, dict[str, int]] | None:
    """Read the prior week's ranks, preserving the baseline on same-week reruns."""
    path = Path(html_path)
    if not path.exists():
        return None

    html = path.read_text(encoding="utf-8", errors="replace")
    same_game_window = (
        current_game_window is not None
        and f"H2H results: {current_game_window[0]} to {current_game_window[1]}" in html
    )
    parser = HTMLTableParser()
    parser.feed(html)
    board_tables = {
        section: table
        for section, table in zip(parser.table_sections, parser.tables)
        if section in {"overall", "mid-major", "bottom"}
    }
    conference_table = next(
        (
            table
            for section, table in zip(parser.table_sections, parser.tables)
            if section == "conferences"
        ),
        None,
    )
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
        if same_game_window and "previous_rank" in headers:
            rank_column = "previous_rank"
        elif section == "bottom" and conference_table:
            headers = conference_table[0]
            table = conference_table
            rank_column = "rank"
        else:
            rank_column = "rank"
        if rank_column not in headers or "team" not in headers:
            raise ValueError(f"{html_path} has an invalid {section} ranking table")
        rank_index = headers.index(rank_column)
        team_index = headers.index("team")
        board_ranks: dict[str, int] = {}
        for row in table[1:]:
            if len(row) <= max(rank_index, team_index):
                raise ValueError(f"{html_path} has a malformed {section} ranking row")
            team = row[team_index].strip()
            if row[rank_index].strip() == "NR":
                continue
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
    """Load completed game results, ignoring schedule-only rows."""
    games = pd.read_csv(csv_path)
    required = {"team", "opponent", "won", "margin", "venue"}
    missing = required - set(games.columns)
    if missing:
        raise ValueError(f"{csv_path} is missing required columns: {', '.join(sorted(missing))}")
    result_columns = ["team", "opponent", "won", "margin"]
    has_any_result = games[result_columns].notna().any(axis=1)
    has_all_results = games[result_columns].notna().all(axis=1)
    if (has_any_result & ~has_all_results).any():
        raise ValueError(f"{csv_path} contains incomplete completed-game rows")
    results = games.loc[has_all_results].copy()
    has_schedule_rows = {"team_a", "team_b", "spread_a"}.issubset(games.columns) and (
        games[["team_a", "team_b", "spread_a"]].notna().all(axis=1).any()
    )
    if results.empty and not has_schedule_rows:
        raise ValueError(f"{csv_path} contains no game rows; add results from the weekly H2H window")
    if results.empty:
        return pd.DataFrame(columns=["team", "opponent", "won", "margin", "venue"])
    if results[list(required)].isna().any().any():
        raise ValueError(f"{csv_path} contains missing game values")

    results["team"] = results["team"].astype(str).str.strip()
    results["opponent"] = results["opponent"].astype(str).str.strip()
    if results["team"].eq("").any() or results["opponent"].eq("").any():
        raise ValueError(f"{csv_path} contains blank team names")

    def parse_result(value: object) -> bool:
        result = str(value).strip().lower()
        if result in {"true", "1", "w", "win"}:
            return True
        if result in {"false", "0", "l", "loss"}:
            return False
        raise ValueError(f"Unrecognized game result: {value!r}; use True/False or W/L")

    results["won"] = results["won"].map(parse_result)
    margins = pd.to_numeric(results["margin"], errors="raise")
    if (margins % 1 != 0).any():
        raise ValueError(f"{csv_path} margins must be whole numbers")
    results["margin"] = margins.astype(int)
    results["venue"] = results["venue"].astype(str).str.strip().str.upper()
    invalid_venues = set(results["venue"]) - {"H", "A", "N"}
    if invalid_venues:
        raise ValueError(
            f"{csv_path} has invalid venues: {', '.join(sorted(invalid_venues))}; use H, A, or N"
        )
    return results


def load_scheduled_games(csv_path: str | Path) -> pd.DataFrame:
    """Load scheduled matchups from optional schedule columns in the games CSV."""
    games = pd.read_csv(csv_path)
    schedule_columns = {"date", "team_a", "team_b", "spread_a", "venue"}
    schedule_identity_columns = {"team_a", "team_b", "spread_a"}
    present_identity_columns = schedule_identity_columns.intersection(games.columns)
    if not present_identity_columns:
        return pd.DataFrame(columns=sorted(schedule_columns))
    missing = schedule_columns - set(games.columns)
    if missing:
        raise ValueError(
            f"{csv_path} is missing schedule columns: {', '.join(sorted(missing))}"
        )

    scheduled = games.loc[games["team_a"].notna() | games["team_b"].notna()].copy()
    if scheduled.empty:
        return pd.DataFrame(columns=[*sorted(schedule_columns), "volatility_idx"])
    if scheduled[list(schedule_columns)].isna().any().any():
        raise ValueError(f"{csv_path} contains incomplete scheduled-game rows")
    scheduled["date"] = pd.to_datetime(scheduled["date"], errors="raise").dt.date
    scheduled["team_a"] = scheduled["team_a"].astype(str).str.strip()
    scheduled["team_b"] = scheduled["team_b"].astype(str).str.strip()
    if scheduled["team_a"].eq("").any() or scheduled["team_b"].eq("").any():
        raise ValueError(f"{csv_path} contains blank scheduled team names")
    scheduled["spread_a"] = pd.to_numeric(scheduled["spread_a"], errors="raise")
    scheduled["venue"] = scheduled["venue"].astype(str).str.strip().str.upper()
    invalid_venues = set(scheduled["venue"]) - {"H", "A", "N"}
    if invalid_venues:
        raise ValueError(
            f"{csv_path} has invalid schedule venues: {', '.join(sorted(invalid_venues))}; "
            "use H, A, or N"
        )
    if "volatility_idx" not in scheduled:
        scheduled["volatility_idx"] = 0.50
    else:
        scheduled["volatility_idx"] = pd.to_numeric(
            scheduled["volatility_idx"].fillna(0.50), errors="raise"
        )
    return scheduled


def compute_frye_upset_index(games_df: pd.DataFrame) -> pd.DataFrame:
    """Score matchups for upset vulnerability using current adjusted FTR ratings."""
    required = {"team_a", "team_b", "ftr_a", "ftr_b", "spread_a", "venue"}
    missing = required - set(games_df.columns)
    if missing:
        raise ValueError(f"Frye Upset Index input is missing: {', '.join(sorted(missing))}")
    if games_df.empty:
        return games_df.copy()

    df = games_df.copy()
    if "volatility_idx" not in df:
        df["volatility_idx"] = 0.50
    for column in ("ftr_a", "ftr_b", "spread_a", "volatility_idx"):
        df[column] = pd.to_numeric(df[column], errors="raise")

    ftr_gap = np.abs(df["ftr_b"] - df["ftr_a"])
    abs_spread = np.abs(df["spread_a"])
    vol = df["volatility_idx"].clip(0.0, 1.0)
    rating_closeness = np.clip(100.0 - (ftr_gap * 4.2), 5.0, 99.0)
    spread_tightness = np.clip(100.0 - (abs_spread * 4.5), 5.0, 99.0)
    venue_weight = df["venue"].str.upper().map(
        {"A": 8.0 * ROAD_WIN_MULTIPLIER, "N": 7.5, "H": 2.5}
    ).fillna(5.0)
    volatility_shift = (vol - 0.50) * 24.0
    raw_fui = (
        0.35 * rating_closeness
        + 0.40 * spread_tightness
        + 0.15 * (venue_weight * 10.0)
        + volatility_shift
    )

    df["favorite"] = np.where(df["ftr_a"] <= df["ftr_b"], df["team_a"], df["team_b"])
    df["underdog"] = np.where(df["ftr_a"] <= df["ftr_b"], df["team_b"], df["team_a"])
    df["fui_score"] = np.clip(raw_fui, 1.0, 99.9).round(1)
    df["dog_win_prob_est"] = np.clip(
        50.0 - (abs_spread * 3.1) + ((df["fui_score"] - 65.0) * 0.25),
        4.0,
        49.5,
    ).round(1)
    df["upset_tier"] = pd.cut(
        df["fui_score"],
        bins=[-1.0, 55.0, 72.0, 82.0, 100.0],
        labels=["Low", "Moderate", "Elevated", "High Alert"],
    )
    df["upset_group"] = np.select(
        [df["fui_score"] >= 82.0, df["fui_score"] >= 55.0],
        ["Upset Alert", "On the Fences"],
        default="Safe... For Now",
    )
    return df.sort_values("fui_score", ascending=False).reset_index(drop=True).head(30)


def build_weekly_upset_board(
    scheduled_games: pd.DataFrame,
    teams_df: pd.DataFrame,
    reference_date: date | None = None,
    window_end: date | None = None,
) -> pd.DataFrame:
    """Score future matchups through Sunday or an explicit seven-day window."""
    if scheduled_games.empty:
        return scheduled_games.copy()
    today = reference_date or datetime.now(ZoneInfo("America/New_York")).date()
    sunday = today + timedelta(days=6 - today.weekday())
    future_games = scheduled_games[scheduled_games["date"] >= today].copy()
    if future_games.empty:
        return future_games
    end_date = window_end or sunday
    start_date = future_games["date"].min()
    if end_date < start_date:
        return future_games.iloc[0:0].copy()
    if (end_date - start_date).days > 6:
        raise ValueError("The scheduled upset-index window cannot exceed seven days")
    upcoming = future_games[future_games["date"] <= end_date].copy()
    if upcoming.empty:
        return upcoming

    ratings = dict(zip(teams_df["team"], teams_df["ftr_adj"]))
    upcoming["ftr_a"] = upcoming["team_a"].map(ratings)
    upcoming["ftr_b"] = upcoming["team_b"].map(ratings)
    missing_teams = sorted(
        set(upcoming.loc[upcoming["ftr_a"].isna(), "team_a"])
        | set(upcoming.loc[upcoming["ftr_b"].isna(), "team_b"])
    )
    if missing_teams:
        raise ValueError(
            "No adjusted FTR rating found for scheduled team(s): "
            + ", ".join(missing_teams)
        )
    return compute_frye_upset_index(upcoming)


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
    bottom = full_board.iloc[::-1].copy()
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
    *,
    conference_rankings: pd.DataFrame,
    has_previous_rankings: bool,
    upset_games: pd.DataFrame | None = None,
    team_logo_urls: dict[str, str] | None = None,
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

    def table_html(board: pd.DataFrame, extra_class: str | None = None) -> str:
        classes = ["ranking-table"]
        if extra_class is not None:
            classes.append(extra_class)
        logo_board = board.copy()
        logos = team_logo_urls or {}
        team_columns = {
            "team", "Team", "Team A", "Team B", "FTR favorite", "Underdog",
            "Winner", "Loser", "School",
        }
        for column in team_columns.intersection(logo_board.columns):
            logo_board[column] = logo_board[column].map(
                lambda value: team_logo_markup(value, logos)
            )
        return logo_board.to_html(
            index=False,
            border=0,
            classes=classes,
            escape=False,
            float_format=lambda value: f"{value:.2f}",
        )

    curated_games = pd.DataFrame(
        [
            {
            "Winner": f"{winner} {winner_score}",
            "Loser": f"{loser} {loser_score}",
            "Upset Alert": "‼️" if flagged else "",
            "Final Score": final_score,
            }
            for winner, winner_score, loser, loser_score, flagged, final_score in JOSH_FRYE_TOP_10_GAMES
        ]
    )
    curated_games_section = f"""
    <section id="josh-frye-top-10">
      <h2>Josh Frye's Top 10 Games of the Week</h2>
          <div class="table-wrap curated-table-wrap">{table_html(curated_games, 'curated-table')}</div>
          <p class="meta curated-legend">‼️ marks Josh Frye's upset alert.</p>
    </section>
"""

    upset_groups = (
        ("upset-alert", "Upset Alert", "alert-high"),
        ("on-the-fences", "On the Fences", "alert-medium"),
        ("safe-for-now", "Safe... For Now", "alert-low"),
    )
    upset_nav = '      <a href="#upset-index">Frye Upset Index Top 30</a>'
    upset_sections = []
    for section_id, group_name, alert_class in upset_groups:
        group_games = (
            upset_games[upset_games["upset_group"] == group_name]
            if upset_games is not None and not upset_games.empty
            else pd.DataFrame()
        )
        content = (
            table_html(
                group_games[
                    [
                        "date",
                        "team_a",
                        "team_b",
                        "favorite",
                        "underdog",
                        "spread_a",
                        "venue",
                        "fui_score",
                        "dog_win_prob_est",
                        "upset_tier",
                    ]
                ].rename(
                    columns={
                        "date": "Date",
                        "team_a": "Team A",
                        "team_b": "Team B",
                        "favorite": "FTR favorite",
                        "underdog": "Underdog",
                        "spread_a": "Estimated spread (A)",
                        "venue": "A venue",
                        "fui_score": "FUI score",
                        "dog_win_prob_est": "Underdog win estimate %",
                        "upset_tier": "Score tier",
                    }
                )
            )
            if not group_games.empty
            else '<p class="meta">No games currently fall in this category.</p>'
        )
        upset_sections.append(
            f"""
                <section id="{section_id}" class="{alert_class}">
          <h3>{group_name}</h3>
          <div class="table-wrap">{content}</div>
        </section>"""
        )
    upset_sections_html = "".join(upset_sections)
    if upset_games is None or upset_games.empty:
        upset_note = (
            '<p class="meta">No scheduled games were found in the selected window. Add the '
            "upcoming matchup rows to games.csv to populate the index.</p>"
        )
    else:
        upset_note = ""
    upset_section = f"""
    <section id="upset-index">
      <h2>Frye Upset Index Top 30</h2>
      <p class="meta">Upcoming matchups with Torvik ratings, ranked by upset vulnerability. Scores of 82+ are Upset Alert; 55-81.9 are On the Fences; below 55 are Safe... For Now. Projected spreads use Torvik adjusted efficiency and tempo with a 3-point home-court adjustment; they are not sportsbook lines. Underdog win percentages are model estimates.</p>
{upset_note}
{upset_sections_html}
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
    th, td {{ padding: 0.65rem 0.8rem; border: 1px solid #e4e9f0; text-align: left; white-space: nowrap; }}
    th {{ background: #eaf0f7; }}
    td:nth-last-child(-n+3), th:nth-last-child(-n+3) {{ text-align: right; }}
    .meta {{ color: #536176; font-size: 0.92rem; }}
    .alert-high h3 {{ color: #a61b1b; }}
    .alert-high .table-wrap {{ border-left: 5px solid #c62828; }}
    .alert-high tbody td {{ background: #fde8e7; }}
    .alert-high thead th {{ background: #f6c9c6; }}
    .alert-medium h3 {{ color: #806000; }}
    .alert-medium .table-wrap {{ border-left: 5px solid #d6a800; }}
    .alert-medium tbody td {{ background: #fff5cc; }}
    .alert-medium thead th {{ background: #f8e29a; }}
    .alert-low h3 {{ color: #246b3b; }}
    .alert-low .table-wrap {{ border-left: 5px solid #3a8d52; }}
    .alert-low tbody td {{ background: #e7f4e8; }}
    .alert-low thead th {{ background: #c7e6cd; }}
    .curated-table-wrap {{ width: min(100%, 720px); margin-inline: auto; }}
    table.curated-table {{ width: 100%; min-width: 0; }}
    .curated-table th, .curated-table td {{ white-space: normal; }}
    .curated-table th:last-child, .curated-table td:last-child {{ text-align: center; }}
    footer {{ margin-top: 2rem; color: #536176; font-size: 0.9rem; }}
    .site-counter {{ display: flex; justify-content: center; margin-top: 1rem; }}
    .site-counter {{ align-items: center; flex-wrap: wrap; gap: 0.75rem; }}
    .site-counter img {{ display: block; width: auto; height: 20px; }}
    .share-control {{ display: flex; align-items: center; flex-wrap: wrap; gap: 0.5rem; }}
    .share-control button {{ padding: 0.3rem 0.55rem; border: 1px solid #536176; border-radius: 4px; background: white; color: #172033; font: inherit; cursor: pointer; }}
    .team-cell {{ display: inline-flex; align-items: center; gap: 0.45rem; }}
    .team-logo {{ width: 24px; height: 24px; object-fit: contain; flex: 0 0 24px; }}
  </style>
</head>
<body>
  <header>
    <h1>Frye Analytics FTR Rankings</h1>
        <p>Lower adjusted FTR scores indicate stronger team standing.</p>
  </header>
  <main>
    <p class="meta">Generated {generated_at} | H2H results: {game_window}</p>
    <p class="meta">{rank_note}</p>
    <nav>
        <a href="#josh-frye-top-10">Josh Frye Top 10</a>
{upset_nav}
    <a href="#overall">Overall Top 20</a>
      <a href="#mid-major">Mid-Major Top 20</a>
            <a href="#bottom">Full Rankings (Worst to Best)</a>
      <a href="#conferences">Conference Rankings</a>
    </nav>
{curated_games_section}
{upset_section}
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
            <h2>Full Rankings (Worst to Best)</h2>
      <div class="table-wrap">{table_html(bottom)}</div>
    </section>
{conference_section}
    <footer>
      Baseline averages Torvik adjusted net efficiency and NCAA NET rank, each
      normalized across Division I to a 0-25 scale. Lower scores are stronger.
            Head-to-head adjustments use the weekly game results supplied to the model.
            <p class="site-counter">
                <img src="{VISITOR_BADGE_URL}" alt="Total site visits" width="100" height="20" referrerpolicy="no-referrer">
                <span class="share-control">
                    <button id="share-message-board" type="button">Share Message Board</button>
                    <span id="message-board-share-count" aria-live="polite">0 shares on this device</span>
                </span>
            </p>
    </footer>
  </main>
    <script>
        (() => {{
            const messageBoardUrl = "{MESSAGE_BOARD_URL}";
            const storageKey = "frye-message-board-shares";
            const shareButton = document.getElementById("share-message-board");
            const shareCount = document.getElementById("message-board-share-count");
            let shareTotal = 0;

            try {{
                const storedCount = Number(window.localStorage.getItem(storageKey));
                if (Number.isSafeInteger(storedCount) && storedCount >= 0) shareTotal = storedCount;
            }} catch {{}}

            const renderShareCount = () => {{
                shareCount.textContent = shareTotal + " shares on this device";
            }};

            const copyMessageBoardUrl = async () => {{
                if (navigator.clipboard && navigator.clipboard.writeText) {{
                    try {{
                        await navigator.clipboard.writeText(messageBoardUrl);
                        return;
                    }} catch {{}}
                }}

                const textArea = document.createElement("textarea");
                textArea.value = messageBoardUrl;
                textArea.style.position = "fixed";
                textArea.style.opacity = "0";
                document.body.appendChild(textArea);
                textArea.select();
                const copied = document.execCommand("copy");
                textArea.remove();
                if (!copied) throw new Error("Unable to copy the Message Board link");
            }};

            shareButton.addEventListener("click", async () => {{
                try {{
                    if (navigator.share) {{
                        await navigator.share({{ title: "Frye Analytics Message Board", url: messageBoardUrl }});
                    }} else {{
                        await copyMessageBoardUrl();
                    }}
                    shareTotal += 1;
                    try {{
                        window.localStorage.setItem(storageKey, String(shareTotal));
                    }} catch {{}}
                    renderShareCount();
                }} catch (error) {{
                    if (!error || error.name !== "AbortError") {{
                        shareCount.textContent = "Share not completed";
                    }}
                }}
            }});

            renderShareCount();
        }})();
    </script>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    teams_data = load_torvik_teams(TORVIK_CSV, NET_RANKINGS_HTML)
    past_week_games = load_games(GAMES_CSV)
    scheduled_games = load_scheduled_games(GAMES_CSV)
    current_game_window = (
        (str(past_week_games["date"].min()), str(past_week_games["date"].max()))
        if not past_week_games.empty
        else None
    )
    overall_top, mid_major_top, bottom_20, conference_rankings = build_ftr_boards(
        teams_data,
        past_week_games,
    )
    previous_rankings = load_previous_board_ranks(SITE_PATH, current_game_window)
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
    schedule_end = (
        scheduled_games["date"].max() if not scheduled_games.empty else None
    )
    upset_games = build_weekly_upset_board(
        scheduled_games,
        conference_rankings,
        window_end=schedule_end,
    )
    write_static_site(
        overall_top,
        mid_major_top,
        bottom_20,
        past_week_games,
        conference_rankings=conference_rankings,
        has_previous_rankings=previous_rankings is not None,
        upset_games=upset_games,
        team_logo_urls=load_espn_team_logo_urls(),
    )

    print("Overall Top 20")
    print(overall_top.to_string(index=False))
    print("\nMid-Major Top 20")
    print(mid_major_top.to_string(index=False))
    print("\nBottom 20")
    print(bottom_20.to_string(index=False))
    print(f"\nWebsite generated at {SITE_PATH}")
