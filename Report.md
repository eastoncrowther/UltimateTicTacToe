# Final Report: AI Bot for CodinGame's Ultimate Tic-Tac-Toe

Code: https://github.com/eastoncrowther/UltimateTicTacToe

## Goal

My goal was to build a bot for CodinGame's Ultimate Tic-Tac-Toe and improve it through several AI techniques. I measured progress two ways: head-to-head win rates between versions on my own machine, and rank on the CodinGame leaderboard.

Going in, I said it would count as working if:

1. each version beat the one before it most of the time, and
2. the bot reached Silver league or above.

The bot made it to Gold, and every version beat the one before it except one: MCTS did not beat minimax. More on that below.

## The game

Ultimate Tic-Tac-Toe is a 3x3 grid of small tic-tac-toe boards. The cell you play in decides which small board your opponent has to play in next. Win a small board and you claim that square on the big board. Get three small boards in a row and you win the game. If the board you're sent to is already won or full, you can play anywhere.

On CodinGame the bot reads the opponent's last move and the list of legal moves from stdin, and prints its move. It gets 1000 ms on the first turn and 100 ms on every turn after. That 100 ms limit ended up shaping almost every decision in the project, especially since I wrote everything in Python.

### v0: Random bot ([bots/random_bot.py](bots/random_bot.py))

Picks a random legal move. The point was to learn the input/output protocol and the CodinGame environment, and to have a baseline that everything else should beat.

### v1: Greedy bot ([bots/greedy_bot.py](bots/greedy_bot.py))

No search at all. It scores every legal move with a few hand-written rules and plays the best one. From most to least important:

1. Win the game if you can.
2. Never send the opponent to a small board where they can win the game.
3. Win a small board, worth more for the center board, then corners.
4. Block the opponent's two-in-a-row in the board you're playing in.
5. Don't send the opponent to a board they can win right away, and don't give them a free move.
6. Prefer the center cell, then corners, then edges.

### v2: Minimax with alpha-beta ([bots/minimax_bot.py](bots/minimax_bot.py))

The search is negamax (minimax written so both players share one function) with alpha-beta pruning. To manage time it uses iterative deepening: it searches depth 1, then 2, then 3, and so on until the time budget runs out, then plays the best move from the deepest search that finished. Moves that win a small board are searched first, which lets alpha-beta cut off more of the tree. The board is stored as bitmasks, where each small board is a 9-bit number per player, so checking for a win is a single table lookup. This made a big difference in Python.

The evaluation function I designed scores a position from the side to move's point of view:

1. Small boards won, weighted by position on the big board (center 4, corners 3, edges 2).
2. For each open small board, its local potential: two-in-a-rows, lines with one mark, and the center cell. I precompute this for every possible small board (3^9 = 19,683 positions) at startup.
3. Big-board lines still open to a player, with a large bonus for holding two boards in one of them.
4. A bonus when the side to move gets a free move.

### v3: Monte Carlo Tree Search ([bots/mcts_bot.py](bots/mcts_bot.py))

Standard UCT: select down the tree with UCB1, expand one node, simulate a game to the end, and backpropagate the result. On top of that I added four things.

The first is tree reuse. After my move and the opponent's reply, the matching grandchild becomes the new root, so last turn's simulations still count. The second is smarter simulations: simulated games are random, except a player who can win the small board they're in always does. The third is an MCTS-Solver. When a position's result is certain (the game is over, the side to move has a winning move, or every move loses), the node is marked proven, and selection always takes proven wins and skips proven losses. Without this, MCTS would keep averaging random games even in endgames it could read exactly.

The last change was turning off the garbage collector. Python's garbage collector caused a 128 ms pause in one test game, which would have been a timeout on CodinGame. I removed parent pointers from the tree, so it has no reference cycles and Python frees old nodes on its own. Then I could turn the collector off.

### Local arena ([tools/arena.py](tools/arena.py))

A small referee that runs two bots as separate processes, talks to them with the same protocol CodinGame uses, and switches who moves first each game. It reports wins, losses, draws and the slowest move. With `--strict`, a move over the time limit counts as a loss, like on CodinGame. It has its own rules implementation, separate from the bots' code, so it also catches bugs in the bots' move generation.

### Local head-to-head results

All matches used `--strict`, so going over the time limit counted as a loss.

| Matchup | Games | Wins | Losses | Draws |
|---|---|---|---|---|
| Greedy vs random | 60 | 59 | 1 | 0 |
| Minimax vs greedy | 20 | 20 | 0 | 0 |
| MCTS vs greedy | 26 | 26 | 0 | 0 |
| Minimax vs MCTS (final versions) | 60 | 39 | 19 | 2 |

Both search bots also beat random 20 out of 20.

The MCTS bot went through several versions while I tuned it. Here are its results against minimax, from MCTS's side:

| MCTS version | Exploration constant C | Games | MCTS win rate |
|---|---|---|---|
| Plain UCT, random simulations | 1.0 | 30 | 37% |
| Plain UCT, random simulations | 0.5 / 0.8 / 1.2 | 40 each | 32% / 28% / 15% |
| Smart simulations | 0.5 / 0.8 / 1.2 | 40 each | 25% / 25% / 32% |
| Smart simulations + solver | 0.5 / 0.8 | 60 each | 33% / 37% |
| Smart simulations + solver | 1.2 (two runs) | 60 each | 42%, then 25% |
| Smart simulations + solver | 1.6 / 2.0 | 60 each | 27% / 17% |
| Final version: smart simulations + solver | 1.0 | 60 | 32% |

Anywhere from 0.5 to 1.6, C didn't make a clear difference. The same setting scored 42% in one run and 25% in the next, so most of the gaps in that table are noise. C = 2.0 was clearly worse. I left the default at C = 1.0 with smart simulations and the solver.

### CodinGame leaderboard

I submitted all four versions, in the order random, greedy, MCTS, minimax, so the strongest one would be the one left on the leaderboard. For each one I loaded the file into the Python 3 IDE, played a test game against the league boss to check the debug output and timing, submitted, and waited for all its battles to finish (about 18 to 20 minutes).

| Version | League when ranked | Final rank |
|---|---|---|
| Random (v0) | Bronze | 175th of 4,647 (typical; see below) |
| Greedy (v1) | Bronze, then Silver | 1st in Bronze; 1st in Silver (of 1,760) |
| MCTS (v3) | Gold | 147th of 2,015 |
| Minimax (v2) | Gold | 90th of 2,015 |

The greedy bot carried the account from Bronze to Gold in about 45 minutes. It finished 1st in Bronze, ahead of the Bronze boss, and was promoted to Silver. Then it finished 1st in Silver, ahead of the Silver boss (TickingShadow), and was promoted to Gold. MCTS and minimax were ranked in Gold, where the boss is MightyCarlo. Both lost their test game against MightyCarlo.

Both search bots stayed inside the 100 ms limit on CodinGame's servers with the 75 ms budget I used locally. In one logged turn, minimax reached depth 6 (about 20,000 nodes) in 76 ms, and MCTS ran about 1,440 iterations in 77 ms.

A few things are worth keeping in mind when reading those ranks. On this run the random bot briefly showed 3rd in Bronze, which was almost certainly luck. The same code was 175th five days earlier and around 721st halfway through this run, so 175th is the fairer number. Ranks from different leagues also don't compare directly, since the leagues had 4,647, 1,760 and 2,015 players. Greedy has no finished Gold rank, because I replaced it with MCTS partway through; it was sitting around 1,250th. Finally, these ranks are a snapshot from 12 December and will move as other people submit.

### Against my success criteria

The league target was met: Gold is one league above my Silver target. The goal of each version beating the last held for greedy over random and minimax over greedy, both by a wide margin, locally and on the leaderboard. It did not hold for MCTS over minimax. MCTS lost to minimax locally, and it ranked lower on the leaderboard (147th vs 90th). At least the local results and the leaderboard agreed with each other.

## Why MCTS lost to minimax

I expected MCTS to be the strongest, since the top bots on this game are mostly MCTS. I think the reason it wasn't is Python. MCTS gets its strength from volume: the top bots run on the order of 100,000 simulations a turn in compiled languages. Mine managed about 3,000 to 9,000 a turn on my laptop, and about 1,440 on CodinGame's server. At that volume the random simulations just don't pick up the short tactics that a 6-ply minimax search with a decent evaluation function sees directly.

Tuning didn't close the gap. The exploration constant barely mattered. Smarter simulations and the solver helped a little, mostly in endgames, but not enough. The bottleneck was simulation speed, not settings.

## Time log (20 hours)

| Date | Hours | What I did |
|---|---|---|
| 12/7 | 2 | Learned the rules and the CodinGame protocol, wrote the random bot, tested it on CodinGame |
| 12/8 | 3 | Wrote the greedy bot and the local arena |
| 12/8 | 4 | Implemented minimax: bitmask board, evaluation function, alpha-beta, iterative deepening, time control |
| 12/10 | 2 | MCTS |
| 12/11 | 1 | MCTS |
| 12/12 | 4 | MCTS |
| 12/12 | 2 | Submitted all four bots on CodinGame and recorded ranks |
| 12/12 | 2 | Wrote this report |
| Total | 20 | |

The 7 hours of MCTS work (12/10 to 12/12) covered the tree and UCB1 selection, tree reuse, fixing the garbage-collector timeout, smart simulations, the solver, and the exploration-constant sweeps against minimax.

## Lessons learned

The biggest lesson was that the time limit is part of the problem, not a detail. In Python, 100 ms isn't much. Bitmasks and lookup tables mattered more than any clever idea, because they decide how deep minimax gets and how many simulations MCTS runs.

A simple rule-based bot also goes surprisingly far. Greedy, with no search at all, won Bronze and Silver outright and beat both league bosses. A lot of the early leagues come down to not walking into one-move threats.

Whether MCTS beats minimax depends on the setting, and specifically on how many simulations can be afforded. In Python with 100 ms, a solid evaluation function plus alpha-beta did better.

Small samples lie. The same MCTS setting scored 42% and then 25% against minimax over 60 games each. I had to stop reading meaning into 5–10 point differences and run more games before trusting any result.

Exceptions can corrupt state. My first minimax bot lost almost every game against the random bot. When time ran out, the search stopped by throwing an exception, which skipped all the "undo move" steps, so the bot's internal board ended up wrong. Saving the position before each search and restoring it on timeout fixed it. My own legal-move list disagreed with the one the referee sends, which is how I found it.

Garbage collection affects timing. A single Python garbage-collection pause turned a 75 ms move into 128 ms. I wouldn't have thought about that in a turn-based game until it happened.

Finally, it pays to build the testing tool early. Having the local arena from day two meant every change got measured, instead of me guessing whether it helped.

## What I'd do differently

I would use a faster language for MCTS. C++ or Rust would give 10–100x more simulations, and that's what MCTS needs. If I stayed in Python, I'd at least profile the simulation loop first, before adding anything else.

I would also combine the two approaches by using the minimax evaluation function inside MCTS, either to stop simulations early and score the position or to bias which moves get explored. That plays to the strength of each.

Instead of picking the evaluation weights by hand, I'd tune them automatically with self-play matches in the arena. I'd also improve minimax further with a transposition table (caching positions already searched) and better move ordering. Minimax ended up being the best bot, so improvements there would have paid off most.

Lastly, I'd run bigger test matches from the start, around 100 games, and run them in parallel. That way I'd know sooner which changes actually helped.

## Code and resources

### For future students

[tools/arena.py](tools/arena.py) is a complete Ultimate Tic-Tac-Toe referee for CodinGame's protocol. It can play any two bots against each other, enforce the time limits, and report results. Future students could use it to focus on the AI instead of the rules and testing setup. The bitmask rules code at the top of [bots/minimax_bot.py](bots/minimax_bot.py) and [bots/mcts_bot.py](bots/mcts_bot.py) is also reusable for anyone writing a fast Python bot.

### Resources I used

1. CodinGame Ultimate Tic-Tac-Toe: https://www.codingame.com/multiplayer/bot-programming/tic-tac-toe
2. Minimax and alpha-beta pruning: https://en.wikipedia.org/wiki/Alpha%E2%80%93beta_pruning
3. Monte Carlo Tree Search: https://en.wikipedia.org/wiki/Monte_Carlo_tree_search
4. L. Kocsis and C. Szepesvári, "Bandit based Monte-Carlo Planning" (2006), where UCT and the UCB1 selection rule come from

