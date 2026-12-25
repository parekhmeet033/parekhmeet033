"""Interactive Community Tic-Tac-Toe updater for the GitHub profile README."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

TTT_START = "<!-- TTT_START -->"
TTT_END = "<!-- TTT_END -->"
WIN_LINES = (
    (0, 1, 2),
    (3, 4, 5),
    (6, 7, 8),
    (0, 3, 6),
    (1, 4, 7),
    (2, 5, 8),
    (0, 4, 8),
    (2, 4, 6),
)


def default_state(leaderboard: dict[str, int] | None = None) -> dict:
    """Return a fresh Tic-Tac-Toe round state, optionally preserving leaderboard."""
    return {
        "board": ["", "", "", "", "", "", "", "", ""],
        "next_turn": "X",
        "status": "in_progress",
        "winner": None,
        "winning_symbol": None,
        "last_player": None,
        "recent_moves": [],
        "leaderboard": dict(leaderboard or {}),
    }


def sanitize_username(username: str) -> str:
    """Keep only valid GitHub handle characters to prevent Markdown injection."""
    cleaned = re.sub(r"[^A-Za-z0-9-]", "", (username or "").strip())
    return cleaned or "player"


def check_winner(board: list[str]) -> str | None:
    """Return 'X' or 'O' if a winning 3-in-a-row line exists, else None."""
    for a, b, c in WIN_LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    return None


def render_ttt_block(state: dict, repo_slug: str) -> str:
    """Render the Markdown block placed between TTT_START and TTT_END."""
    board = state["board"]
    status = state["status"]
    next_turn = state["next_turn"]
    base_issue_url = f"https://github.com/{repo_slug}/issues/new"

    if status == "won" and state.get("winner"):
        winner = sanitize_username(state["winner"])
        sym = state.get("winning_symbol") or ""
        status_line = (
            f"🎉 **[@{winner}](https://github.com/{winner}) ({sym}) wins this round!** "
            "Click **Start a new game** below for a fresh board."
        )
    elif status == "draw":
        status_line = (
            "🤝 **It's a draw!** Click **Start a new game** below for a rematch."
        )
    elif all(cell == "" for cell in board):
        status_line = (
            "Game ready — **X** moves first! Click any ⬜ cell below to make the opening move."
        )
    else:
        status_line = f"Game in progress — it's **{next_turn}**'s turn!"

    rows = []
    for row_start in range(0, 9, 3):
        cells = []
        for idx in range(row_start, row_start + 3):
            val = board[idx]
            if val == "X":
                cells.append("❌")
            elif val == "O":
                cells.append("⭕")
            elif status == "in_progress":
                move_url = (
                    f"{base_issue_url}?title=ttt%7Cmove%7C{idx}"
                    "&body=Just+click+%27Submit+new+issue%27"
                )
                cells.append(f"[⬜]({move_url})")
            else:
                cells.append("⬜")
        rows.append("| " + " | ".join(cells) + " |")

    new_game_url = (
        f"{base_issue_url}?title=ttt%7Cnew&body=Just+click+%27Submit+new+issue%27"
    )

    lines = [
        "## 🎮 Community Tic-Tac-Toe",
        "",
        status_line,
        "",
        "|   |   |   |",
        "| - | - | - |",
        *rows,
        "",
        "> **How to play:** Click any ⬜ empty cell above — it opens a GitHub Issue. "
        "Just hit **Submit new issue** and the board updates automatically!",
        "",
        f"[🆕 Start a new game]({new_game_url})",
        "",
        "**Last few moves**",
        "",
    ]

    recent = state.get("recent_moves") or []
    if recent:
        lines.extend(["| Move | Who |", "| ---- | --- |"])
        for entry in recent[:6]:
            who = sanitize_username(entry.get("player", ""))
            lines.append(
                f"| Cell {entry['cell']} ({entry['symbol']}) | [@{who}](https://github.com/{who}) |"
            )
    else:
        lines.append("_No moves yet in this round — claim the first square!_")

    lines.extend(["", "**🏆 Leaderboard (top 20)**", ""])
    leaderboard = state.get("leaderboard") or {}
    if leaderboard:
        sorted_leaders = sorted(
            leaderboard.items(),
            key=lambda kv: (-int(kv[1]), kv[0].lower()),
        )[:20]
        lines.extend(["| Moves | Who |", "| ----- | --- |"])
        for raw_user, count in sorted_leaders:
            who = sanitize_username(raw_user)
            lines.append(f"| {count} | [@{who}](https://github.com/{who}) |")
    else:
        lines.append("_Be the first to join the leaderboard!_")

    return "\n".join(lines)


def update_readme_content(readme_text: str, state: dict, repo_slug: str) -> str:
    """Replace the block between TTT_START and TTT_END cleanly."""
    start_idx = readme_text.find(TTT_START)
    end_idx = readme_text.find(TTT_END)
    if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
        raise ValueError("README.md is missing valid TTT_START / TTT_END markers.")

    rendered = render_ttt_block(state, repo_slug)
    before = readme_text[: start_idx + len(TTT_START)]
    after = readme_text[end_idx:]
    return f"{before}\n\n{rendered}\n\n{after}"


def process_issue_event(
    state: dict,
    issue_title: str,
    author: str,
    repo_slug: str,
) -> tuple[dict, bool, str]:
    """Process one 'ttt|...' issue command. Return (new_state, changed, reply_md)."""
    clean_author = sanitize_username(author)
    parts = [p.strip() for p in (issue_title or "").strip().split("|")]
    if not parts or parts[0].lower() != "ttt":
        return state, False, "Ignored: issue title does not start with `ttt|`."

    action = parts[1].lower() if len(parts) > 1 else ""

    if action == "new":
        if state.get("status") == "in_progress" and all(c == "" for c in state["board"]):
            return (
                state,
                False,
                "The board is already fresh and ready for **X**'s opening move!",
            )
        fresh = default_state(leaderboard=state.get("leaderboard"))
        return (
            fresh,
            True,
            f"🆕 Fresh Tic-Tac-Toe round started by @{clean_author}! **X** moves first — [head back to the profile](https://github.com/{repo_slug}).",
        )

    if action == "move":
        if len(parts) != 3 or not parts[2].isdigit():
            return (
                state,
                False,
                "Invalid move format. Expected `ttt|move|<0-8>` — please click an empty ⬜ cell on the profile.",
            )
        cell_idx = int(parts[2])
        if not 0 <= cell_idx <= 8:
            return (
                state,
                False,
                f"Cell `{cell_idx}` is out of range (must be `0` through `8`).",
            )
        if state.get("status") != "in_progress":
            return (
                state,
                False,
                f"This round is already over! Click **Start a new game** on [the profile](https://github.com/{repo_slug}) to start a fresh board.",
            )
        if state["board"][cell_idx] != "":
            return (
                state,
                False,
                f"Cell `{cell_idx}` is already taken! Please pick an empty ⬜ cell on [the profile](https://github.com/{repo_slug}).",
            )
        if state.get("last_player") and state["last_player"].lower() == clean_author.lower():
            return (
                state,
                False,
                f"Nice enthusiasm, @{clean_author}! You made the previous move, so let another community member play next!",
            )

        symbol = state["next_turn"]
        updated = {
            "board": list(state["board"]),
            "next_turn": "O" if symbol == "X" else "X",
            "status": "in_progress",
            "winner": None,
            "winning_symbol": None,
            "last_player": clean_author,
            "recent_moves": list(state.get("recent_moves") or []),
            "leaderboard": dict(state.get("leaderboard") or {}),
        }
        updated["board"][cell_idx] = symbol
        updated["recent_moves"].insert(
            0, {"cell": cell_idx, "symbol": symbol, "player": clean_author}
        )
        updated["recent_moves"] = updated["recent_moves"][:6]
        updated["leaderboard"][clean_author] = (
            int(updated["leaderboard"].get(clean_author, 0)) + 1
        )

        winner_sym = check_winner(updated["board"])
        if winner_sym:
            updated["status"] = "won"
            updated["winner"] = clean_author
            updated["winning_symbol"] = winner_sym
            reply = (
                f"🎉 **@{clean_author}** placed **{symbol}** at cell `{cell_idx}` and **won the round**! "
                f"[View updated board](https://github.com/{repo_slug})."
            )
        elif all(c != "" for c in updated["board"]):
            updated["status"] = "draw"
            reply = (
                f"🤝 **@{clean_author}** placed **{symbol}** at cell `{cell_idx}` — it's a **draw**! "
                f"[View updated board](https://github.com/{repo_slug})."
            )
        else:
            reply = (
                f"✅ **@{clean_author}** placed **{symbol}** at cell `{cell_idx}`! "
                f"Now it's **{updated['next_turn']}**'s turn on [the profile](https://github.com/{repo_slug})."
            )
        return updated, True, reply

    return (
        state,
        False,
        "Unknown command. Use `ttt|move|<0-8>` or `ttt|new`.",
    )


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    state_path = Path(os.environ.get("TTT_STATE_PATH", root / ".ttt_state.json"))
    readme_path = Path(os.environ.get("TTT_README_PATH", root / "README.md"))
    comment_path = Path(os.environ.get("TTT_COMMENT_PATH", root / ".ttt_comment.md"))
    repo_slug = os.environ.get("GITHUB_REPOSITORY", "parekhmeet033/parekhmeet033")
    issue_title = os.environ.get("ISSUE_TITLE", "")
    issue_author = os.environ.get("ISSUE_AUTHOR", "")

    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    else:
        state = default_state()

    new_state, changed, reply_md = process_issue_event(
        state=state,
        issue_title=issue_title,
        author=issue_author,
        repo_slug=repo_slug,
    )

    comment_path.write_text(reply_md + "\n", encoding="utf-8")

    if changed:
        state_path.write_text(
            json.dumps(new_state, indent=2) + "\n",
            encoding="utf-8",
        )
        readme_text = readme_path.read_text(encoding="utf-8")
        updated_readme = update_readme_content(readme_text, new_state, repo_slug)
        readme_path.write_text(updated_readme, encoding="utf-8")

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with Path(github_output).open("a", encoding="utf-8") as fh:
            fh.write(f"changed={'true' if changed else 'false'}\n")


if __name__ == "__main__":
    main()
