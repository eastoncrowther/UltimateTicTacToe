"""Local referee: play two bots against each other over the CodinGame protocol.

Each bot runs as its own process and reads/writes exactly what it would on
CodinGame. Bots alternate who moves first. Prints wins/losses/draws and the
slowest move each bot made.

Usage:
    python3 tools/arena.py bots/minimax_bot.py bots/random_bot.py --games 20
    python3 tools/arena.py A.py B.py --games 20 --strict   # over time limit = loss
    python3 tools/arena.py A.py B.py --games 1 --debug     # show bots' stderr
"""
import argparse
import subprocess
import sys
import time

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6),
         (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

FIRST_LIMIT_MS = 1000
TURN_LIMIT_MS = 100
DEBUG = False


def line_winner(cells):
    for a, b, c in LINES:
        if cells[a] and cells[a] == cells[b] == cells[c] and cells[a] != 3:
            return cells[a]
    return 0


class Board:
    """Plain, readable rules implementation (independent of the bots' code)."""

    def __init__(self):
        self.cells = [[0] * 9 for _ in range(9)]   # [small board][cell], 0 / 1 / 2
        self.small = [0] * 9                       # 0 open, 1/2 winner, 3 full with no winner
        self.nxt = -1

    def legal(self):
        boards = [self.nxt] if self.nxt != -1 else [b for b in range(9) if self.small[b] == 0]
        return [(b, c) for b in boards for c in range(9) if self.cells[b][c] == 0]

    def play(self, p, b, c):
        self.cells[b][c] = p
        w = line_winner(self.cells[b])
        if w:
            self.small[b] = w
        elif all(self.cells[b]):
            self.small[b] = 3
        self.nxt = c if self.small[c] == 0 else -1

    def winner(self):
        """1 or 2 = winner, 0 = draw, None = game not over."""
        w = line_winner(self.small)
        if w:
            return w
        if all(self.small):
            n1, n2 = self.small.count(1), self.small.count(2)
            return 1 if n1 > n2 else 2 if n2 > n1 else 0
        return None


def rc(b, c):
    return (b // 3) * 3 + c // 3, (b % 3) * 3 + c % 3


def bc(r, c):
    return (r // 3) * 3 + c // 3, (r % 3) * 3 + c % 3


def play_game(cmd1, cmd2, strict):
    """Bot 1 moves first. Returns (winner, max_ms_bot1, max_ms_bot2, reason)."""
    procs = {p: subprocess.Popen([sys.executable, cmd], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=None if DEBUG else subprocess.DEVNULL,
                                 text=True, bufsize=1)
             for p, cmd in ((1, cmd1), (2, cmd2))}
    board = Board()
    last = (-1, -1)
    turns = {1: 0, 2: 0}
    max_ms = {1: 0.0, 2: 0.0}
    p = 1
    try:
        while True:
            moves = board.legal()
            msg = f"{last[0]} {last[1]}\n{len(moves)}\n" + "".join(
                "%d %d\n" % rc(b, c) for b, c in sorted(moves, key=lambda m: rc(*m)))
            proc = procs[p]
            t0 = time.perf_counter()
            try:
                proc.stdin.write(msg)
                proc.stdin.flush()
                line = proc.stdout.readline()
            except BrokenPipeError:   # the bot already exited
                line = ""
            ms = (time.perf_counter() - t0) * 1000
            limit = FIRST_LIMIT_MS if turns[p] == 0 else TURN_LIMIT_MS
            if turns[p] > 0:
                max_ms[p] = max(max_ms[p], ms)
            turns[p] += 1
            if not line:
                return 3 - p, max_ms[1], max_ms[2], f"bot {p} crashed"
            if strict and ms > limit:
                return 3 - p, max_ms[1], max_ms[2], f"bot {p} timed out ({ms:.0f} ms)"
            r, c = map(int, line.split()[:2])
            b, c2 = bc(r, c)
            if (b, c2) not in moves:
                return 3 - p, max_ms[1], max_ms[2], f"bot {p} illegal move {r} {c}"
            board.play(p, b, c2)
            last = (r, c)
            w = board.winner()
            if w is not None:
                return w, max_ms[1], max_ms[2], "normal"
            p = 3 - p
    finally:
        for proc in procs.values():
            proc.kill()
            proc.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bot_a")
    ap.add_argument("bot_b")
    ap.add_argument("--games", type=int, default=10)
    ap.add_argument("--strict", action="store_true",
                    help="a move over the CodinGame time limit loses the game")
    ap.add_argument("--debug", action="store_true",
                    help="show the bots' stderr (debug output and crashes)")
    args = ap.parse_args()
    global DEBUG
    DEBUG = args.debug

    wins = {"A": 0, "B": 0, "draw": 0}
    slowest = {"A": 0.0, "B": 0.0}
    for g in range(args.games):
        a_first = g % 2 == 0
        first, second = (args.bot_a, args.bot_b) if a_first else (args.bot_b, args.bot_a)
        w, ms1, ms2, reason = play_game(first, second, args.strict)
        ms_a, ms_b = (ms1, ms2) if a_first else (ms2, ms1)
        slowest["A"] = max(slowest["A"], ms_a)
        slowest["B"] = max(slowest["B"], ms_b)
        if w == 0:
            res = "draw"
        else:
            res = "A" if (w == 1) == a_first else "B"
        wins[res] += 1
        note = "" if reason == "normal" else f"  ({reason})"
        print(f"game {g + 1:3d}: A {'first ' if a_first else 'second'} -> {res}{note}", flush=True)

    n = args.games
    print(f"\nA = {args.bot_a}\nB = {args.bot_b}")
    print(f"A wins {wins['A']}/{n} ({100 * wins['A'] / n:.0f}%), "
          f"B wins {wins['B']}/{n}, draws {wins['draw']}")
    print(f"slowest move after turn 1: A {slowest['A']:.0f} ms, B {slowest['B']:.0f} ms "
          f"(limits: {FIRST_LIMIT_MS} ms first turn, {TURN_LIMIT_MS} ms after)")


if __name__ == "__main__":
    main()
