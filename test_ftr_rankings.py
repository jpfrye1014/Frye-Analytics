import tempfile
import unittest
from pathlib import Path

import pandas as pd

from ftr_rankings import (
    HTMLTableParser,
    add_rank_movement,
    build_ftr_boards,
    build_weekly_upset_board,
    compute_frye_upset_index,
    load_games,
    load_previous_board_ranks,
    load_scheduled_games,
    load_torvik_teams,
    team_logo_markup,
    update_ftr_top20,
    write_static_site,
)


class LoadTorvikTeamsTests(unittest.TestCase):
    def write_inputs(self, directory: str, include_uconn: bool = True) -> tuple[Path, Path]:
        teams = pd.DataFrame(
            [
                {"team": "Alpha", "conf": "A", "record": "1-0", "adjoe": 110, "adjde": 10},
                {"team": "Beta", "conf": "B", "record": "1-0", "adjoe": 60, "adjde": 10},
                {
                    "team": "Connecticut",
                    "conf": "C",
                    "record": "1-0",
                    "adjoe": 10,
                    "adjde": 10,
                },
            ]
        )
        torvik_path = Path(directory) / "torvik.csv"
        teams.to_csv(torvik_path, index=False)

        net_rows = [
            "<tr><th>Rank</th><th>School</th></tr>",
            "<tr><td>3</td><td>Alpha</td></tr>",
            "<tr><td>1</td><td>Beta</td></tr>",
        ]
        if include_uconn:
            net_rows.append("<tr><td>2</td><td>UConn</td></tr>")
        else:
            net_rows.append("<tr><td>2</td><td>Unknown</td></tr>")
        net_path = Path(directory) / "net.html"
        net_path.write_text(f"<table>{''.join(net_rows)}</table>", encoding="utf-8")
        return torvik_path, net_path

    def test_blends_normalized_ratings_equally_and_matches_ncaa_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            torvik_path, net_path = self.write_inputs(directory)

            teams = load_torvik_teams(torvik_path, net_path).set_index("team")

        self.assertEqual(teams.loc["Alpha", "torvik_ftr"], 0.0)
        self.assertEqual(teams.loc["Alpha", "net_ftr"], 25.0)
        self.assertEqual(teams.loc["Alpha", "ftr_base"], 12.5)
        self.assertEqual(teams.loc["Beta", "ftr_base"], 6.25)
        self.assertEqual(teams.loc["Connecticut", "net_rank"], 2)
        self.assertEqual(teams.loc["Connecticut", "ftr_base"], 18.75)

    def test_rejects_incomplete_net_team_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            torvik_path, net_path = self.write_inputs(directory, include_uconn=False)

            with self.assertRaisesRegex(ValueError, "missing NET ranks for: Connecticut"):
                load_torvik_teams(torvik_path, net_path)

    def test_rejects_nonconsecutive_net_ranks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            torvik_path, net_path = self.write_inputs(directory)
            net_path.write_text(
                net_path.read_text(encoding="utf-8").replace("<td>3</td>", "<td>4</td>"),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "consecutive integers"):
                load_torvik_teams(torvik_path, net_path)


class RankingHistoryTests(unittest.TestCase):
    def test_reads_previous_rankings_from_tracked_board_page(self) -> None:
        sections = "".join(
            f'<section id="{section}"><table><tr><th>rank</th><th>team</th>'
            f'<th>previous_rank</th><th>movement</th></tr>'
            f'<tr><td>1</td><td>Alpha</td><td>NR</td><td>--</td></tr></table></section>'
            for section in ("overall", "mid-major", "bottom")
        )
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(sections, encoding="utf-8")

            previous = load_previous_board_ranks(page)

        self.assertEqual(previous, {key: {"Alpha": 1} for key in ("overall", "mid-major", "bottom")})

    def test_ignores_pre_tracking_page_as_a_baseline(self) -> None:
        sections = "".join(
            f'<section id="{section}"><table><tr><th>rank</th><th>team</th></tr>'
            f'<tr><td>1</td><td>Alpha</td></tr></table></section>'
            for section in ("overall", "mid-major", "bottom")
        )
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(sections, encoding="utf-8")

            self.assertIsNone(load_previous_board_ranks(page))

    def test_same_week_rerun_preserves_previous_rank_baseline(self) -> None:
        sections = "".join(
            f'<section id="{section}"><table><tr><th>rank</th><th>team</th>'
            f'<th>previous_rank</th><th>movement</th></tr>'
            f'<tr><td>1</td><td>Alpha</td><td>4</td><td>+3</td></tr></table></section>'
            for section in ("overall", "mid-major", "bottom")
        )
        html = '<p>H2H results: 2026-12-14 to 2026-12-20</p>' + sections
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(html, encoding="utf-8")

            previous = load_previous_board_ranks(
                page,
                current_game_window=("2026-12-14", "2026-12-20"),
            )

        self.assertEqual(previous, {key: {"Alpha": 4} for key in ("overall", "mid-major", "bottom")})

    def test_full_bottom_board_uses_previous_conference_ranks_for_new_week(self) -> None:
        sections = "".join(
            f'<section id="{section}"><table><tr><th>rank</th><th>team</th>'
            f'<th>previous_rank</th><th>movement</th></tr>'
            f'<tr><td>1</td><td>Alpha</td><td>4</td><td>+3</td></tr></table></section>'
            for section in ("overall", "mid-major", "bottom")
        )
        conferences = (
            '<section id="conferences"><table><tr><th>rank</th><th>team</th></tr>'
            '<tr><td>10</td><td>Alpha</td></tr><tr><td>20</td><td>Beta</td></tr>'
            '</table></section>'
        )
        html = '<p>H2H results: 2026-12-14 to 2026-12-20</p>' + sections + conferences
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(html, encoding="utf-8")

            previous = load_previous_board_ranks(
                page,
                current_game_window=("2026-12-21", "2026-12-27"),
            )

        self.assertEqual(previous["bottom"], {"Alpha": 10, "Beta": 20})

    def test_rank_movement_handles_risers_and_new_board_entries(self) -> None:
        board = pd.DataFrame(
            [
                {"rank": 2, "team": "Alpha"},
                {"rank": 8, "team": "Beta"},
            ]
        )

        result = add_rank_movement(board, {"Alpha": 5})

        self.assertEqual(result["previous_rank"].tolist(), [5, "NR"])
        self.assertEqual(result["movement"].tolist(), ["+3", "NEW"])

    def test_assigns_conference_rank_by_adjusted_ftr(self) -> None:
        teams = pd.DataFrame(
            [
                {"team": "Alpha", "conf": "A", "record": "1-0", "ftr_base": 3.0},
                {"team": "Beta", "conf": "A", "record": "1-0", "ftr_base": 1.0},
                {"team": "Gamma", "conf": "B", "record": "1-0", "ftr_base": 2.0},
            ]
        )
        games = pd.DataFrame(columns=["team", "opponent", "won", "margin", "venue"])

        board = update_ftr_top20(teams, games, top_n=3).set_index("team")

        self.assertEqual(board.loc["Alpha", "conference_rank"], 2)
        self.assertEqual(board.loc["Beta", "conference_rank"], 1)
        self.assertEqual(board.loc["Gamma", "conference_rank"], 1)

    def test_bottom_board_includes_all_teams_worst_first(self) -> None:
        teams = pd.DataFrame(
            [
                {"team": "Alpha", "conf": "ACC", "record": "1-0", "ftr_base": 1.0},
                {"team": "Beta", "conf": "A", "record": "1-0", "ftr_base": 2.0},
                {"team": "Gamma", "conf": "B", "record": "1-0", "ftr_base": 3.0},
            ]
        )
        games = pd.DataFrame(columns=["team", "opponent", "won", "margin", "venue"])

        _, _, bottom, _ = build_ftr_boards(teams, games)

        self.assertEqual(bottom["team"].tolist(), ["Gamma", "Beta", "Alpha"])
        self.assertEqual(bottom["conf"].tolist(), ["B", "A", "ACC"])


class StaticSiteTests(unittest.TestCase):
    def test_curated_top_ten_is_first_section_and_preserves_user_order(self) -> None:
        empty_board = pd.DataFrame(columns=["rank", "team"])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "index.html"
            write_static_site(
                empty_board,
                empty_board,
                empty_board,
                pd.DataFrame(columns=["date"]),
                output_path=output,
                conference_rankings=empty_board,
                has_previous_rankings=False,
                upset_games=pd.DataFrame(),
            )
            html = output.read_text(encoding="utf-8")

        curated_start = html.index('<section id="josh-frye-top-10">')
        self.assertLess(curated_start, html.index('<section id="upset-index">'))
        self.assertLess(curated_start, html.index('<section id="overall">'))
        nav = html[html.index("<nav>"):html.index("</nav>")]
        self.assertNotIn("github.com/jpfrye1014/Frye-Analytics/issues", nav)
        self.assertIn('id="share-message-board"', html)
        self.assertIn('id="message-board-share-count"', html)
        self.assertIn("navigator.share", html)
        self.assertIn("navigator.clipboard.writeText(messageBoardUrl)", html)
        self.assertIn("window.localStorage.setItem(storageKey, String(shareTotal))", html)
        parser = HTMLTableParser()
        parser.feed(html)
        curated_table = next(
            table
            for section, table in zip(parser.table_sections, parser.tables)
            if section == "josh-frye-top-10"
        )
        headers = curated_table[0]
        rows = [dict(zip(headers, row)) for row in curated_table[1:]]
        self.assertEqual(headers, ["Winner", "Loser", "Upset Alert", "Final Score"])
        self.assertEqual(
            [
                (row["Winner"], row["Loser"], row["Upset Alert"], row["Final Score"])
                for row in rows
            ],
            [
                ("Utah State 101", "George Washington 88", "", "George Washington 78–Utah State 68"),
                ("Duke 86", "Texas Tech 79", "", "Duke 68–Texas Tech 48"),
                ("Georgetown 68", "UConn 65", "‼️", ""),
                ("Ohio State 79", "MVSU 63", "", ""),
                ("Providence 80", "Villanova 79", "‼️", ""),
                ("UCSB 77", "Fresno State 62", "", ""),
                ("Georgia Tech 71", "Longwood 69", "‼️", ""),
                ("SMU 80", "Oklahoma 69", "", ""),
                ("Oregon State 92", "Santa Clara 85", "", ""),
                ("Seton Hall 100", "St. John's 97", "‼️", ""),
            ],
        )
        self.assertIn(".curated-table-wrap { width: min(100%, 720px); margin-inline: auto; }", html)
        self.assertIn("table.curated-table { width: 100%; min-width: 0; }", html)
        self.assertIn("‼️ marks Josh Frye's upset alert.", html)
        self.assertIn('alt="Total site visits"', html)
        self.assertIn("visitor-badge.laobi.icu/badge?page_id=jpfrye1014.Frye-Analytics", html)

    def test_team_logo_markup_escapes_names_and_supports_score_suffixes(self) -> None:
        logo_urls = {"utahstate": "https://example.com/utah-state.png"}

        logo_markup = team_logo_markup("Utah State 101", logo_urls)

        self.assertIn('class="team-logo"', logo_markup)
        self.assertIn('src="https://example.com/utah-state.png"', logo_markup)
        self.assertIn("Utah State 101", logo_markup)
        self.assertEqual(
            team_logo_markup("Alpha & Beta", logo_urls),
            "Alpha &amp; Beta",
        )


class FryeUpsetIndexTests(unittest.TestCase):
    def test_ranks_top_30_and_groups_games_by_index_score(self) -> None:
        games = pd.DataFrame(
            [
                {
                    "team_a": "Alpha",
                    "team_b": "Beta",
                    "ftr_a": 1.0,
                    "ftr_b": 1.0,
                    "spread_a": 0.0,
                    "venue": "A",
                    "volatility_idx": 1.0,
                },
                {
                    "team_a": "Gamma",
                    "team_b": "Delta",
                    "ftr_a": 0.0,
                    "ftr_b": 10.0,
                    "spread_a": 5.0,
                    "venue": "H",
                    "volatility_idx": 0.5,
                },
                {
                    "team_a": "Epsilon",
                    "team_b": "Zeta",
                    "ftr_a": 0.0,
                    "ftr_b": 20.0,
                    "spread_a": 20.0,
                    "venue": "H",
                    "volatility_idx": 0.5,
                },
            ]
        )

        board = compute_frye_upset_index(games)

        self.assertEqual(board["team_a"].tolist(), ["Alpha", "Gamma", "Epsilon"])
        self.assertEqual(
            board["upset_group"].tolist(),
            ["Upset Alert", "On the Fences", "Safe... For Now"],
        )
        self.assertEqual(board.loc[0, "favorite"], "Alpha")
        self.assertEqual(board.loc[0, "fui_score"], 99.9)
        self.assertEqual(len(compute_frye_upset_index(pd.concat([games] * 11))), 30)

    def test_weekly_board_includes_games_today_through_sunday(self) -> None:
        scheduled = pd.DataFrame(
            [
                {
                    "date": pd.Timestamp("2026-12-09").date(),
                    "team_a": "Alpha",
                    "team_b": "Beta",
                    "spread_a": -1.0,
                    "venue": "N",
                    "volatility_idx": 0.5,
                },
                {
                    "date": pd.Timestamp("2026-12-10").date(),
                    "team_a": "Alpha",
                    "team_b": "Beta",
                    "spread_a": -1.0,
                    "venue": "N",
                    "volatility_idx": 0.5,
                },
                {
                    "date": pd.Timestamp("2026-12-14").date(),
                    "team_a": "Alpha",
                    "team_b": "Beta",
                    "spread_a": -1.0,
                    "venue": "N",
                    "volatility_idx": 0.5,
                },
            ]
        )
        teams = pd.DataFrame(
            [
                {"team": "Alpha", "ftr_adj": 1.0},
                {"team": "Beta", "ftr_adj": 2.0},
            ]
        )

        board = build_weekly_upset_board(
            scheduled,
            teams,
            reference_date=pd.Timestamp("2026-12-09").date(),
        )

        self.assertEqual(
            board["date"].tolist(),
            [pd.Timestamp("2026-12-09").date(), pd.Timestamp("2026-12-10").date()],
        )
        monday_board = build_weekly_upset_board(
            scheduled,
            teams,
            reference_date=pd.Timestamp("2026-12-07").date(),
        )
        self.assertEqual(
            monday_board["date"].tolist(),
            [pd.Timestamp("2026-12-09").date(), pd.Timestamp("2026-12-10").date()],
        )

    def test_weekly_board_honors_explicit_seven_day_window(self) -> None:
        scheduled = pd.DataFrame(
            [
                {
                    "date": pd.Timestamp(f"2026-12-{day}").date(),
                    "team_a": "Alpha",
                    "team_b": "Beta",
                    "spread_a": -1.0,
                    "venue": "N",
                    "volatility_idx": 0.5,
                }
                for day in ("15", "20", "21")
            ]
        )
        teams = pd.DataFrame(
            [
                {"team": "Alpha", "ftr_adj": 1.0},
                {"team": "Beta", "ftr_adj": 2.0},
            ]
        )

        board = build_weekly_upset_board(
            scheduled,
            teams,
            reference_date=pd.Timestamp("2026-12-14").date(),
            window_end=pd.Timestamp("2026-12-21").date(),
        )

        self.assertEqual(
            board["date"].tolist(),
            [
                pd.Timestamp("2026-12-15").date(),
                pd.Timestamp("2026-12-20").date(),
                pd.Timestamp("2026-12-21").date(),
            ],
        )

    def test_loaders_separate_completed_results_and_scheduled_games(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "games.csv"
            pd.DataFrame(
                [
                    {
                        "date": "2026-12-06",
                        "team": "Alpha",
                        "opponent": "Beta",
                        "won": True,
                        "margin": 3,
                        "venue": "H",
                        "team_a": None,
                        "team_b": None,
                        "spread_a": None,
                        "volatility_idx": None,
                    },
                    {
                        "date": "2026-12-10",
                        "team": None,
                        "opponent": None,
                        "won": None,
                        "margin": None,
                        "venue": "A",
                        "team_a": "Alpha",
                        "team_b": "Beta",
                        "spread_a": -2.5,
                        "volatility_idx": None,
                    },
                ]
            ).to_csv(path, index=False)

            results = load_games(path)
            scheduled = load_scheduled_games(path)

        self.assertEqual(len(results), 1)
        self.assertEqual(len(scheduled), 1)
        self.assertEqual(scheduled.iloc[0]["volatility_idx"], 0.5)


if __name__ == "__main__":
    unittest.main()
