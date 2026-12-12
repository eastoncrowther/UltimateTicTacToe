"""Version 3: Monte Carlo Tree Search (UCT) for Ultimate Tic-Tac-Toe.

How it works: each turn, until the time budget runs out, repeat
  1. Selection:   walk down the tree from the root, at each node picking the
                  child with the best UCB1 score (win rate + exploration bonus).
  2. Expansion:   at a node with untried moves, add one child for one of them.
  3. Simulation:  play random moves from there to the end of the game
                  (except that a player who can win a small board does).
  4. Backprop:    walk back up, adding the result to every node on the path.
Then play the root move that was visited most.

MCTS-Solver: when a position's result is certain (the game is over there, the
side to move has a move that wins, or every move loses), the node is marked
`proven`. Selection always takes a proven win and avoids proven losses, and
the final move choice does the same. Without this, MCTS keeps averaging random
games even in positions it could read exactly, which costs it endgames.

The tree is kept between turns: after our move and the opponent's reply, the
matching grandchild becomes the new root, so earlier simulations still count.

State layout (a flat list of ints, so a copy per simulation is cheap):
  s[0:9]   player 0's cells, one 9-bit mask per small board
  s[9:18]  player 1's cells
  s[18]    small boards won by player 0 (9-bit mask)
  s[19]    small boards won by player 1
  s[20]    small boards that are closed (won or full)
  s[21]    small board the side to move must play in (-1 = any open board)
Small board b = (row // 3) * 3 + col // 3, cell c = (row % 3) * 3 + col % 3.
Players are 0 (us) and 1 (opponent).

The whole bot is a single file because CodinGame takes one file.
"""
import gc
import math
import os
import random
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
# WINNING_CELLS[m]: cells that would complete a line for a player owning mask m
# (whether or not they are empty; AND with the empty mask before use).
WINNING_CELLS = [sum(1 << c for c in range(9) if not m >> c & 1 and IS_WIN[m | 1 << c])
                 for m in range(512)]

# Exploration constant in UCB1. Higher = explore more. Can be overridden with
# the MCTS_C environment variable for local tuning.
C = float(os.environ.get("MCTS_C", "1.0"))

# Rollout policy: 1 = take a move that wins a small board when there is one,
# 0 = uniformly random. Can be overridden with MCTS_ROLLOUT for experiments.
SMART_ROLLOUT = os.environ.get("MCTS_ROLLOUT", "1") == "1"

DRAW = 2   # "winner" value for a drawn game

# Time per turn (seconds): CodinGame allows 1000 ms on the first turn and 100 ms
# after. Leave a margin for I/O and timer jitter.
FIRST_TURN_BUDGET = 0.80
TURN_BUDGET = 0.075


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

def new_state():
    return [0] * 21 + [-1]


def legal_moves(s):
    """List of (board, cell) for the side to move."""
    nxt = s[21]
    if nxt != -1:
        return [(nxt, c) for c in BITS[FULL & ~(s[nxt] | s[9 + nxt])]]
    moves = []
    for b in BITS[FULL & ~s[20]]:
        moves.extend((b, c) for c in BITS[FULL & ~(s[b] | s[9 + b])])
    return moves


def play(s, p, b, c):
    """Apply player p's move. Returns the winner (0, 1 or DRAW) or None."""
    i = p * 9 + b
    m = s[i] | (1 << c)
    s[i] = m
    if IS_WIN[m]:
        s[18 + p] |= 1 << b
        s[20] |= 1 << b
        if IS_WIN[s[18 + p]]:
            return p
    elif m | s[(1 - p) * 9 + b] == FULL:
        s[20] |= 1 << b
    closed = s[20]
    s[21] = -1 if closed >> c & 1 else c
    if closed == FULL:
        a, o = POPCOUNT[s[18]], POPCOUNT[s[19]]
        return 0 if a > o else 1 if o > a else DRAW
    return None


def rollout(s, p):
    """Play random moves from state s (p to move) to the end. Returns the winner.

    With SMART_ROLLOUT, a player who can win the small board they are playing
    in always does. For speed, a free move picks a random open board, then a
    cell in it (slightly different from a uniform pick over all legal moves).
    """
    choice = random.choice
    smart = SMART_ROLLOUT
    while True:
        b = s[21]
        if b == -1:
            b = choice(BITS[FULL & ~s[20]])
        empty = FULL & ~(s[b] | s[9 + b])
        if smart:
            winning = WINNING_CELLS[s[p * 9 + b]] & empty
            c = choice(BITS[winning or empty])
        else:
            c = choice(BITS[empty])
        w = play(s, p, b, c)
        if w is not None:
            return w
        p ^= 1


# ---------------------------------------------------------------------------
# Search tree
# ---------------------------------------------------------------------------

class Node:
    # No parent pointer: a tree without reference cycles is freed by reference
    # counting alone, so the garbage collector can stay off (see main).
    __slots__ = ("move", "children", "untried", "player",
                 "wins", "visits", "winner", "proven")

    def __init__(self, move, player, untried, winner=None):
        self.move = move          # (board, cell) that led here
        self.player = player      # player who made `move`; wins are from their side
        self.untried = untried    # legal moves not yet expanded
        self.children = []
        self.wins = 0.0
        self.visits = 0
        self.winner = winner      # set if the game is over at this node
        # Proven winner (0 or 1) with best play from here, or None if unknown.
        self.proven = winner if winner == 0 or winner == 1 else None


def search(root, root_state, deadline):
    """Run MCTS iterations from `root` until `deadline`. Returns the iteration count."""
    log, sqrt = math.log, math.sqrt
    now = time.perf_counter
    iterations = 0
    while True:
        # Always run at least one iteration, so the root has a child to play.
        if iterations & 15 == 0 and iterations and now() > deadline:
            return iterations
        iterations += 1
        node = root
        path = [root]
        s = root_state[:]

        # 1. Selection (stops at a proven node: its result is already known)
        while node.proven is None and not node.untried and node.children:
            log_n = log(node.visits)
            best, best_val = None, -1.0
            for ch in node.children:
                if ch.proven is not None:
                    if ch.proven == ch.player:     # a winning move: take it
                        best = ch
                        break
                    continue                       # a losing move: skip it
                val = ch.wins / ch.visits + C * sqrt(log_n / ch.visits)
                if val > best_val:
                    best, best_val = ch, val
            if best is None:
                # Every move loses for the side to move (normally already
                # caught by the solver update below; this is a safety net).
                node.proven = node.player
                break
            node = best
            path.append(node)
            play(s, node.player, *node.move)

        # 2. Expansion and 3. Simulation
        winner = node.proven if node.proven is not None else node.winner
        if winner is None:
            if node.untried:
                untried = node.untried
                i = random.randrange(len(untried))
                untried[i], untried[-1] = untried[-1], untried[i]
                move = untried.pop()
                p = 1 - node.player
                w = play(s, p, *move)
                child = Node(move, p, [] if w is not None else legal_moves(s), w)
                node.children.append(child)
                path.append(child)
                winner = w if w is not None else rollout(s, 1 - p)
            else:
                winner = DRAW   # no moves left; cannot happen with the rules above

        # 4. Backpropagation
        for node in path:
            node.visits += 1
            if winner == node.player:
                node.wins += 1.0
            elif winner == DRAW:
                node.wins += 0.5

        # Solver: if the leaf is proven, try to prove its ancestors too.
        for i in range(len(path) - 2, -1, -1):
            child, parent = path[i + 1], path[i]
            if child.proven is None or parent.proven is not None:
                break
            if child.proven == child.player:
                # The side to move at `parent` has a winning move.
                parent.proven = child.player
            elif not parent.untried and all(ch.proven == parent.player
                                            for ch in parent.children):
                # Every move from `parent` loses for the side to move.
                parent.proven = parent.player
            else:
                break
        if root.proven is not None:
            return iterations   # result is certain; no point searching more


def choose_move(root):
    """A proven win if there is one; else the most-visited move not proven to lose."""
    for ch in root.children:
        if ch.proven == ch.player:
            return ch
    safe = [ch for ch in root.children if ch.proven != 1 - ch.player]
    return max(safe or root.children, key=lambda ch: ch.visits)


def to_bc(row, col):
    return (row // 3) * 3 + col // 3, (row % 3) * 3 + col % 3


def to_rc(b, c):
    return (b // 3) * 3 + c // 3, (b % 3) * 3 + c % 3


def advance(root, move, player, state_after):
    """The subtree for `move` from `root`, or a fresh node if it was never expanded."""
    if root is not None:
        for ch in root.children:
            if ch.move == move:
                return ch
    return Node(move, player, legal_moves(state_after))


def main():
    # The garbage collector can pause for tens of ms in the middle of a search.
    # The tree has no reference cycles, so reference counting frees discarded
    # subtrees and the collector isn't needed.
    gc.disable()
    state = new_state()
    root = None
    first = True
    while True:
        opp_row, opp_col = map(int, input().split())
        start = time.perf_counter()

        count = int(input())
        actions = [tuple(map(int, input().split())) for _ in range(count)]

        if opp_row == -1:
            root = Node(None, 1, [to_bc(r, c) for r, c in actions])
        else:
            move = to_bc(opp_row, opp_col)
            play(state, 1, *move)
            root = advance(root, move, 1, state)

        # Sanity check: our move generator should agree with the referee.
        if sorted(to_bc(r, c) for r, c in actions) != sorted(legal_moves(state)):
            print("WARNING: move generator disagrees with referee", file=sys.stderr)

        reused = root.visits
        budget = FIRST_TURN_BUDGET if first else TURN_BUDGET
        first = False
        iterations = search(root, state, start + budget)

        best = choose_move(root)
        play(state, 0, *best.move)
        root = advance(root, best.move, 0, state)

        row, col = to_rc(*best.move)
        elapsed = (time.perf_counter() - start) * 1000
        proven = {None: "", 0: " PROVEN WIN", 1: " PROVEN LOSS"}[root.proven]
        print(f"iters={iterations} reused={reused} visits={best.visits} "
              f"winrate={best.wins / best.visits:.2f} time={elapsed:.0f}ms{proven}",
              file=sys.stderr, flush=True)
        print(f"{row} {col}", flush=True)


if __name__ == "__main__":
    main()
