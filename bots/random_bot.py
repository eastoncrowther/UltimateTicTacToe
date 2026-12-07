"""Version 0: random-move bot for CodinGame's Ultimate Tic-Tac-Toe.

Each turn the referee sends the opponent's last move and the list of legal
moves. We pick one legal move uniformly at random. This bot is the baseline
that every later version should beat.
"""
import random
import sys


def read_ints():
    return [int(x) for x in input().split()]


def main():
    while True:
        # Opponent's last move as global coordinates 0-8 (-1 -1 if we move first).
        opp_row, opp_col = read_ints()

        valid_action_count = int(input())
        valid_actions = [tuple(read_ints()) for _ in range(valid_action_count)]

        row, col = random.choice(valid_actions)

        # Debug output goes to stderr; 
        print(f"opp=({opp_row},{opp_col}) options={valid_action_count}", file=sys.stderr, flush=True)
        print(f"{row} {col}", flush=True)


if __name__ == "__main__":
    main()
