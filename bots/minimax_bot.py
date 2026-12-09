"""Version 2: minimax (negamax) with alpha-beta pruning for Ultimate Tic-Tac-Toe.

How it works:
  * The bot keeps its own copy of the board, updated with the opponent's move
    (from the input) and our own move (when we print it).
  * Each turn it runs iterative deepening: depth 1, 2, 3, ... until the time
    budget is used up, then plays the best move of the deepest search that
    finished.
  * Each search is negamax with alpha-beta pruning. Leaves are scored by a
    hand-designed evaluation function (see `evaluate`).

Board representation (bitmasks, for speed in Python):
  * boards[p][b] : 9-bit mask of the cells player p owns in small board b.
  * macro[p]     : 9-bit mask of the small boards player p has won.
  * closed       : 9-bit mask of small boards that are won or full.
  * nxt          : small board the side to move must play in (-1 = any open board).
  Small board b = (row // 3) * 3 + col // 3, cell c = (row % 3) * 3 + col % 3.
  Players are 0 (us) and 1 (opponent).

The whole bot is a single file because CodinGame takes one file.
"""
import sys
import time


LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8),
         (0, 3, 6), (1, 4, 7), (2, 5, 8),
         (0, 4, 8), (2, 4, 6)]
LINE_MASKS = [(1 << a) | (1 << b) | (1 << c) for a, b, c in LINES]
FULL = 0b111111111

IS_WIN = [any(m & lm == lm for lm in LINE_MASKS) for m in range(512)]
POPCOUNT = [bin(m).count("1") for m in range(512)]
BITS = [[i for i in range(9) if m >> i & 1] for m in range(512)]



WIN_SCORE = 1_000_000          
POS_WEIGHT = [3, 2, 3,         
              2, 4, 2,         
              3, 2, 3]         
SMALL_WIN = 30                 
MACRO_LINE = [0, 8, 60, 0]     
LOCAL_TWO = 6                  
LOCAL_ONE = 1                  
LOCAL_CENTER = 1               
FREE_MOVE = 20                 

def _local_score(mine, theirs):
    """Score of an open small board for the owner of `mine` (opponent subtracted)."""
    score = 0
    for lm in LINE_MASKS:
        a, b = POPCOUNT[mine & lm], POPCOUNT[theirs & lm]
        if b == 0:
            score += LOCAL_TWO if a == 2 else LOCAL_ONE if a == 1 else 0
        elif a == 0:
            score -= LOCAL_TWO if b == 2 else LOCAL_ONE if b == 1 else 0
    if mine & 16:
        score += LOCAL_CENTER
    elif theirs & 16:
        score -= LOCAL_CENTER
    return score


LOCAL = {}
for _m in range(512):
    for _t in range(512):
        if _m & _t == 0:
            LOCAL[_m * 512 + _t] = _local_score(_m, _t)


class Timeout(Exception):
    pass


class Game:
    def __init__(self):
        self.boards = [[0] * 9, [0] * 9]
        self.macro = [0, 0]
        self.closed = 0
        self.nxt = -1
        self.deadline = 0.0
        self.nodes = 0


    def legal_moves(self):
        """List of (board, cell) for the side to move."""
        b0, b1 = self.boards
        if self.nxt != -1:
            b = self.nxt
            return [(b, c) for c in BITS[FULL & ~(b0[b] | b1[b])]]
        moves = []
        for b in BITS[FULL & ~self.closed]:
            moves.extend((b, c) for c in BITS[FULL & ~(b0[b] | b1[b])])
        return moves

    def play(self, p, b, c):
        """Apply a move and return the info needed to undo it."""
        undo = (p, b, self.boards[p][b], self.macro[p], self.closed, self.nxt)
        mask = self.boards[p][b] | (1 << c)
        self.boards[p][b] = mask
        if IS_WIN[mask]:
            self.macro[p] |= 1 << b
            self.closed |= 1 << b
        elif mask | self.boards[1 - p][b] == FULL:
            self.closed |= 1 << b
        self.nxt = -1 if self.closed >> c & 1 else c
        return undo

    def undo(self, u):
        p, b, mask, macro, closed, nxt = u
        self.boards[p][b] = mask
        self.macro[p] = macro
        self.closed = closed
        self.nxt = nxt

    def result(self, p):
        """After player p moved: +1 if p won, -1 if p lost, 0 draw, None if not over."""
        if IS_WIN[self.macro[p]]:
            return 1
        if self.closed == FULL:
            mine, theirs = POPCOUNT[self.macro[p]], POPCOUNT[self.macro[1 - p]]
            return (mine > theirs) - (mine < theirs)
        return None

    def empty_cells(self):
        """Empty cells in open small boards: an upper bound on the moves left."""
        b0, b1 = self.boards
        return sum(9 - POPCOUNT[b0[b] | b1[b]] for b in BITS[FULL & ~self.closed])


    def evaluate(self, me):
        """Heuristic score of a non-terminal position, from `me`'s point of view.

        1. Won small boards, weighted by where they sit on the big board.
        2. For each open small board, its local potential (open lines with one
           or two marks, plus the center cell), weighted the same way.
        3. Macro lines: for each big-board line not blocked for a player, a
           bonus for how many of its boards that player already owns.
        4. A bonus if the side to move may play anywhere (a free move).
        """
        op = 1 - me
        mm, om = self.macro[me], self.macro[op]
        closed = self.closed
        mine, theirs = self.boards[me], self.boards[op]
        score = 0

        for b in BITS[mm]:
            score += SMALL_WIN * POS_WEIGHT[b]
        for b in BITS[om]:
            score -= SMALL_WIN * POS_WEIGHT[b]

        for b in BITS[FULL & ~closed]:
            score += LOCAL[mine[b] * 512 + theirs[b]] * POS_WEIGHT[b]

        drawn = closed & ~(mm | om)
        blocked_for_me = om | drawn
        blocked_for_op = mm | drawn
        for lm in LINE_MASKS:
            if not lm & blocked_for_me:
                score += MACRO_LINE[POPCOUNT[mm & lm]]
            if not lm & blocked_for_op:
                score -= MACRO_LINE[POPCOUNT[om & lm]]

        if self.nxt == -1:
            score += FREE_MOVE   
        return score

    def ordered(self, moves, p):
        """Moves that win a small board first: helps alpha-beta cut sooner."""
        mine = self.boards[p]
        winning = [m for m in moves if IS_WIN[mine[m[0]] | (1 << m[1])]]
        if not winning:
            return moves
        return winning + [m for m in moves if not IS_WIN[mine[m[0]] | (1 << m[1])]]

    def negamax(self, p, depth, ply, alpha, beta):
        """Best score for player p (to move) searching `depth` more plies."""
        self.nodes += 1
        if self.nodes & 255 == 0 and time.perf_counter() > self.deadline:
            raise Timeout
        if depth == 0:
            return self.evaluate(p)

        best = -WIN_SCORE * 2
        for b, c in self.ordered(self.legal_moves(), p):
            u = self.play(p, b, c)
            r = self.result(p)
            if r is None:
                score = -self.negamax(1 - p, depth - 1, ply + 1, -beta, -alpha)
            else:
                score = r * (WIN_SCORE - ply)
            self.undo(u)
            if score > best:
                best = score
                if score > alpha:
                    alpha = score
                    if alpha >= beta:
                        break
        return best

    def search_root(self, moves, depth):
        """One alpha-beta search at fixed depth. Returns (best_score, moves sorted best-first)."""
        alpha, beta = -WIN_SCORE * 2, WIN_SCORE * 2
        scored = []
        for b, c in moves:
            u = self.play(0, b, c)
            r = self.result(0)
            if r is None:
                score = -self.negamax(1, depth - 1, 1, -beta, -alpha)
            else:
                score = r * WIN_SCORE
            self.undo(u)
            scored.append((score, (b, c)))
            if score > alpha:
                alpha = score

        scored.sort(key=lambda s: -s[0])
        return scored[0][0], [m for _, m in scored]

    def choose(self, moves, budget):
        """Iterative deepening within `budget` seconds. Returns (move, depth, score)."""
        self.deadline = time.perf_counter() + budget
        self.nodes = 0
        moves = self.ordered(moves, 0)
        best_move, best_depth, best_score = moves[0], 0, 0
        depth = 1
        max_depth = self.empty_cells()
        # A Timeout unwinds the search without undoing its moves, so save the
        # position first and restore it if the search is cut off.
        saved = ([self.boards[0][:], self.boards[1][:]], self.macro[:], self.closed, self.nxt)
        while depth <= max_depth:
            try:
                score, moves = self.search_root(moves, depth)
            except Timeout:
                boards, macro, self.closed, self.nxt = saved
                self.boards = [boards[0][:], boards[1][:]]
                self.macro = macro[:]
                break
            best_move, best_depth, best_score = moves[0], depth, score
            if abs(score) >= WIN_SCORE - 100:
                break   
            depth += 1
        return best_move, best_depth, best_score


def to_bc(row, col):
    return (row // 3) * 3 + col // 3, (row % 3) * 3 + col % 3


def to_rc(b, c):
    return (b // 3) * 3 + c // 3, (b % 3) * 3 + c % 3


FIRST_TURN_BUDGET = 0.80
TURN_BUDGET = 0.075


def main():
    game = Game()
    first = True
    while True:
        opp_row, opp_col = map(int, input().split())
        start = time.perf_counter()
        if opp_row != -1:
            game.play(1, *to_bc(opp_row, opp_col))

        count = int(input())
        actions = [tuple(map(int, input().split())) for _ in range(count)]
        moves = [to_bc(r, c) for r, c in actions]

        # Sanity check: our move generator should agree with the referee.
        if sorted(moves) != sorted(game.legal_moves()):
            print("WARNING: move generator disagrees with referee", file=sys.stderr)

        budget = FIRST_TURN_BUDGET if first else TURN_BUDGET
        budget -= time.perf_counter() - start
        first = False

        (b, c), depth, score = game.choose(moves, budget)
        game.play(0, b, c)
        row, col = to_rc(b, c)
        elapsed = (time.perf_counter() - start) * 1000
        print(f"depth={depth} score={score} nodes={game.nodes} time={elapsed:.0f}ms",
              file=sys.stderr, flush=True)
        print(f"{row} {col}", flush=True)


if __name__ == "__main__":
    main()
