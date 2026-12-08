"""Version 1: rule-based greedy bot for CodinGame's Ultimate Tic-Tac-Toe.

No search: each legal move gets a score from a handful of hand-written rules
that look only at the move itself and where it sends the opponent. The bot
plays the highest-scoring move, breaking ties at random.

Rules, roughly from most to least important:
  1. Win the game outright.
  2. Never send the opponent to a small board where they can win the game.
  3. Win a small board (more for the center board, then corners).
  4. Block the opponent from winning the small board we're playing in.
  5. Don't send the opponent to a board they can win, or give them a free
     move (sending them to a board that is already won or full).
  6. Prefer good cells: center, then corners, then edges.

Board representation: cells[b][c] is 0 (empty), 1 (us) or 2 (opponent), where
small board b = (row // 3) * 3 + col // 3 and cell c = (row % 3) * 3 + col % 3.
small[b] is 0 (open), 1 or 2 (winner), or 3 (full with no winner).
"""
import random
import sys

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8),
         (0, 3, 6), (1, 4, 7), (2, 5, 8),
         (0, 4, 8), (2, 4, 6)]

ME, OPP = 1, 2

POS_WEIGHT = [3, 2, 3,
              2, 4, 2,
              3, 2, 3]

# Rule scores.
WIN_GAME = 100_000
OPP_WINS_GAME_NEXT = -50_000
WIN_SMALL = 100           
BLOCK_SMALL = 60           
OPP_WINS_SMALL_NEXT = -80  
FREE_MOVE_FOR_OPP = -50
CELL = 5                   


def is_win(grid, p):
    return any(grid[a] == grid[b] == grid[c] == p for a, b, c in LINES)


def can_win_now(grid, p):
    """Cells where p completes a line in this 3x3 grid (a list, maybe empty)."""
    return [c for c in range(9) if grid[c] == 0 and
            any(c in line and sum(grid[x] == p for x in line) == 2 for line in LINES)]


class Board:
    def __init__(self):
        self.cells = [[0] * 9 for _ in range(9)]
        self.small = [0] * 9

    def play(self, p, b, c):
        self.cells[b][c] = p
        if is_win(self.cells[b], p):
            self.small[b] = p
        elif all(self.cells[b]):
            self.small[b] = 3

    def wins_small(self, p, b, c):
        """Would p playing (b, c) win small board b?"""
        grid = self.cells[b][:]
        grid[c] = p
        return is_win(grid, p)

    def wins_game_with(self, p, b):
        """Would p winning small board b also win the game?"""
        small = self.small[:]
        small[b] = p
        return is_win(small, p)


def score_move(board, b, c):
    score = 0

    if board.wins_small(ME, b, c):
        if board.wins_game_with(ME, b):
            return WIN_GAME
        score += WIN_SMALL * POS_WEIGHT[b]

    if c in can_win_now(board.cells[b], OPP):
        score += BLOCK_SMALL * POS_WEIGHT[b]

    board.cells[b][c] = ME
    old_small = board.small[b]
    if is_win(board.cells[b], ME):
        board.small[b] = ME
    elif all(board.cells[b]):
        board.small[b] = 3
    target = c
    if board.small[target] != 0:
        score += FREE_MOVE_FOR_OPP
    elif can_win_now(board.cells[target], OPP):
        if board.wins_game_with(OPP, target):
            score += OPP_WINS_GAME_NEXT
        else:
            score += OPP_WINS_SMALL_NEXT * POS_WEIGHT[target]
    board.cells[b][c] = 0
    board.small[b] = old_small

    score += CELL * POS_WEIGHT[c]
    return score


def to_bc(row, col):
    return (row // 3) * 3 + col // 3, (row % 3) * 3 + col % 3


def main():
    board = Board()
    while True:
        opp_row, opp_col = map(int, input().split())
        if opp_row != -1:
            board.play(OPP, *to_bc(opp_row, opp_col))

        count = int(input())
        actions = [tuple(map(int, input().split())) for _ in range(count)]

        scored = [(score_move(board, *to_bc(r, c)), random.random(), (r, c))
                  for r, c in actions]
        best_score, _, (row, col) = max(scored)
        board.play(ME, *to_bc(row, col))

        print(f"opp=({opp_row},{opp_col}) options={count} score={best_score}",
              file=sys.stderr, flush=True)
        print(f"{row} {col}", flush=True)


if __name__ == "__main__":
    main()
