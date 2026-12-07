# Ultimate Tic-Tac-Toe: Rules and CodinGame Setup

## Game rules

- The board is a 3x3 grid of small tic-tac-toe boards, so 9x9 cells in total.
- Players take turns placing their mark in an empty cell.
- The cell your opponent just played (its position inside its
  small board) picks the small board you must play in next. Example: if the opponent
  plays the top-right cell of any small board, you must play in the top-right small board.
- If that target small board is already won or full, you may play in any
  empty cell of any small board that is still open.
- A small board is won by getting three in a row inside it, as in normal tic-tac-toe.
  Once a small board is won (or full) no one can play in it again.
- Win three small boards in a row on the big board.
- If no moves are left and no one has three small boards in a row, the player who won more small boards wins    Equal counts is a draw.

## League differences on CodinGame

- Wood: plain 3x3 tic-tac-toe. Coordinates are 0-2.
- Bronze and above: full Ultimate Tic-Tac-Toe on the 9x9 grid. Coordinates are 0-8.

The referee always sends the list of legal moves, so the same random bot works in
every league.

## Input/output protocol

Each turn the bot reads, from stdin:

1. `opponentRow opponentCol`: the opponent's last move. `-1 -1` on the first turn
   if we play first.
2. `validActionCount`: the number of legal moves.
3. `validActionCount` lines of `row col`: each legal move.

The bot prints one line to stdout: `row col`.

- Coordinates are global: row and column 0-8 across the whole 9x9 grid.
  Small board index = `(row // 3) * 3 + (col // 3)`; cell inside it =
  `(row % 3) * 3 + (col % 3)`.
- Debug output must go to stderr, since anything on stdout is read as a move.

## Time limits

- First turn: 1000 ms.
- Every later turn: 100 ms.

These limits matter for the minimax and MCTS versions: search has to stop in time
and return the best move found so far.

## Running locally

Feed the bot a sample turn by hand:

```
printf -- '-1 -1\n3\n0 0\n4 4\n8 8\n' | python3 bots/random_bot.py
```

It prints one of the three moves and then exits with an `EOFError`, because the input ends.
On CodinGame the referee keeps the input going, so this does not happen there.
