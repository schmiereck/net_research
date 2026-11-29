"""5 x 5 Capture-Go (Atari-Go): the first to capture a stone wins (PLAN_TRAINER Phase F, idea of the user 2026-11-29).

Rules: the players place stones in turn on empty points of a 5 x 5 board; a group without liberties is captured, and
the first capture wins the game (+1 / -1). A move without liberties that captures nothing (suicide) is illegal; a
player without a legal move loses; a full board without capture is a draw (0). Who starts is drawn per game.

Interface (as the other games, no change to the framework): the agent moves a CURSOR over the board with
left / right / up / down and places a stone with fire (an illegal fire does nothing). The opponent answers
at once. Image (16 x 16): every point is a 3 x 3 cell, the stone a 2 x 2 block in its corner (own GREEN, opponent
RED), the cursor a BLUE L along the cell's free edge.

Expert: alpha-beta (negamax) over bitboards, depth EXPERT_DEPTH, with the immediate capture checked at every node
(a side with an opponent group in atari wins at once); moves ordered: defend own groups in atari, then by
liberties gained. The expert chooses a target point once per turn and walks the cursor there (x first, then y),
then fires. Opponents (the rungs of the ladder):
    capturego_rand   random legal moves, but takes a capture when it can
    capturego        depth 1 search (takes captures, avoids giving one away) with 20 % random legal moves
    capturego_hard   depth 2 search with 5 % random legal moves
"""
import numpy as np

from ...spec import BLUE, DOWN, FIRE, GREEN, LEFT, RED, RIGHT, UP
from ..base import Game
from .common import canvas

N = 5
FULL = (1 << (N * N)) - 1
COL0 = sum(1 << (r * N) for r in range(N))
COL4 = sum(1 << (r * N + N - 1) for r in range(N))
WIN = 1000
EXPERT_DEPTH = 3
ORDER = sorted(range(N * N), key=lambda p: abs(p // N - 2) + abs(p % N - 2))      # centre first
BITS = [1 << p for p in range(N * N)]


def nb(b):
    """Neighbours of the points in bitboard b."""
    return (((b << 1) & ~COL0) | ((b >> 1) & ~COL4) | (b << N) | (b >> N)) & FULL


def group(bit, colour):
    g = bit
    while True:
        g2 = g | (nb(g) & colour)
        if g2 == g:
            return g
        g = g2


def popcount(x):
    return bin(x).count("1")


def groups(colour):
    out, rest = [], colour
    while rest:
        low = rest & -rest
        g = group(low, colour)
        out.append(g)
        rest &= ~g
    return out


def play(own, opp, p):
    """own (side to move) plays p -> (own, opp, captured) or None if illegal."""
    bit = BITS[p]
    if (own | opp) & bit:
        return None
    own2 = own | bit
    empty = FULL & ~(own2 | opp)
    adj = nb(bit) & opp
    while adj:
        low = adj & -adj
        g = group(low, opp)
        if not nb(g) & empty:
            return own2, opp, True
        adj &= ~g
    if not nb(group(bit, own2)) & empty:
        return None                                          # suicide
    return own2, opp, False


def atari_points(own, opp):
    """Points where `own` (to move) captures at once: the single liberties of opponent groups."""
    empty = FULL & ~(own | opp)
    pts = 0
    for g in groups(opp):
        lib = nb(g) & empty
        if lib and not lib & (lib - 1):
            pts |= lib
    return pts


def evaluate(own, opp):
    """Side to move: own (no immediate capture for it). Fewer liberties of the weakest group is worse."""
    empty = FULL & ~(own | opp)
    lo = [popcount(nb(g) & empty) for g in groups(own)] or [5]
    lp = [popcount(nb(g) & empty) for g in groups(opp)] or [5]
    return (min(lo) - min(lp)) + 0.1 * (sum(lo) - sum(lp))


def moves(own, opp):
    """Candidate points in search order: own groups' last liberties first, then centre first."""
    empty = FULL & ~(own | opp)
    urgent = atari_points(opp, own)                          # where the opponent would capture
    first = [p for p in ORDER if urgent & BITS[p]]
    return first + [p for p in ORDER if empty & BITS[p] and not urgent & BITS[p]]


def negamax(own, opp, depth, alpha, beta):
    if atari_points(own, opp):
        return WIN + depth
    if depth == 0:
        return evaluate(own, opp)
    best, any_legal = -WIN - 100, False
    for p in moves(own, opp):
        r = play(own, opp, p)
        if r is None:
            continue
        any_legal = True
        v = -negamax(r[1], r[0], depth - 1, -beta, -alpha)
        if v > best:
            best = v
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best if any_legal else -WIN - depth


_cache = {}


def best_move(own, opp, depth):
    """The search's move for `own` (deterministic: first best in move order), or None without a legal move."""
    key = (own, opp, depth)
    if key in _cache:
        return _cache[key]
    cap = atari_points(own, opp)
    if cap:
        mv = next(p for p in ORDER if cap & BITS[p])
    else:
        mv, best, alpha = None, -WIN - 200, -WIN - 200
        for p in moves(own, opp):
            r = play(own, opp, p)
            if r is None:
                continue
            v = -negamax(r[1], r[0], depth - 1, -WIN - 200, -alpha)
            if v > best:
                best, mv = v, p
            alpha = max(alpha, best)
    if len(_cache) > 500_000:
        _cache.clear()
    _cache[key] = mv
    return mv


def legal(own, opp):
    return [p for p in range(N * N) if play(own, opp, p) is not None]


class CaptureGo(Game):
    max_steps = 400
    actions = [LEFT, RIGHT, UP, DOWN, FIRE]
    opp_depth, opp_eps = 1, 0.2

    def reset(self):
        self.me, self.op = 0, 0
        self.cur = (2, 2)
        self.target = None
        if self.rng.random() < 0.5:
            self._opp_move()

    def _opp_move(self):
        """-> reward for the agent (-1 if the opponent captures or the agent then has no move) and done."""
        mv = None
        if self.opp_depth == 0 or self.rng.random() < self.opp_eps:
            cap = atari_points(self.op, self.me)
            if cap and self.opp_depth == 0:
                mv = next(p for p in ORDER if cap & BITS[p])
            else:
                lg = legal(self.op, self.me)
                if not lg:
                    return 1.0, True
                mv = int(self.rng.choice(lg))
        else:
            mv = best_move(self.op, self.me, self.opp_depth)
            if mv is None:
                return 1.0, True
        self.op, self.me, cap = play(self.op, self.me, mv)
        if cap:
            return -1.0, True
        if not legal(self.me, self.op):
            return -1.0, True
        if not FULL & ~(self.me | self.op):
            return 0.0, True
        return 0.0, False

    def step(self, action):
        r, c = self.cur
        if action == LEFT:
            c = max(0, c - 1)
        elif action == RIGHT:
            c = min(N - 1, c + 1)
        elif action == UP:
            r = max(0, r - 1)
        elif action == DOWN:
            r = min(N - 1, r + 1)
        self.cur = (r, c)
        if action != FIRE:
            return 0.0, False
        res = play(self.me, self.op, r * N + c)
        if res is None:
            return 0.0, False
        self.me, self.op, cap = res
        self.target = None
        if cap:
            return 1.0, True
        if not FULL & ~(self.me | self.op):
            return 0.0, True
        return self._opp_move()

    def render(self):
        img = canvas()
        for p in range(N * N):
            r, c = divmod(p, N)
            col = GREEN if self.me & BITS[p] else RED if self.op & BITS[p] else None
            if col is not None:
                img[:, 3 * r:3 * r + 2, 3 * c:3 * c + 2] = np.array(col, np.float32)[:, None, None]
        r, c = self.cur
        img[2, 3 * r + 2, 3 * c:3 * c + 3] = 1.0
        img[2, 3 * r:3 * r + 2, 3 * c + 2] = 1.0
        return img

    def expert(self):
        if self.target is None:
            self.target = best_move(self.me, self.op, EXPERT_DEPTH)
            if self.target is None:
                return FIRE
        tr, tc = divmod(self.target, N)
        r, c = self.cur
        if c < tc:
            return RIGHT
        if c > tc:
            return LEFT
        if r < tr:
            return DOWN
        if r > tr:
            return UP
        return FIRE


class CaptureGoRand(CaptureGo):
    opp_depth, opp_eps = 0, 1.0


class CaptureGoHard(CaptureGo):
    opp_depth, opp_eps = 2, 0.05


SLOT0 = 26          # first symbol slot (spec.OUT_AREAS["symbol"]): the point p is played with action SLOT0 + p


class CaptureGoNum(CaptureGo):
    """The points numbered (suggestion of the user 2026-11-29): the agent names the point of its stone directly,
    one action per move (slots SLOT0 .. SLOT0 + 24, a softmax over the 25 points; an occupied or suicide point does
    nothing). No cursor in the image. Same rules, opponent and expert search as CaptureGo."""
    actions = [SLOT0 + p for p in range(N * N)]
    max_steps = 100

    def step(self, action):
        res = play(self.me, self.op, int(action) - SLOT0)
        if res is None:
            return 0.0, False
        self.me, self.op, cap = res
        if cap:
            return 1.0, True
        if not FULL & ~(self.me | self.op):
            return 0.0, True
        return self._opp_move()

    def render(self):
        img = canvas()
        for p in range(N * N):
            r, c = divmod(p, N)
            col = GREEN if self.me & BITS[p] else RED if self.op & BITS[p] else None
            if col is not None:
                img[:, 3 * r:3 * r + 2, 3 * c:3 * c + 2] = np.array(col, np.float32)[:, None, None]
        return img

    def expert(self):
        mv = best_move(self.me, self.op, EXPERT_DEPTH)
        return SLOT0 + (mv if mv is not None else 0)


class CaptureGoNumRand(CaptureGoNum):
    opp_depth, opp_eps = 0, 1.0


class CaptureGoNumHard(CaptureGoNum):
    opp_depth, opp_eps = 2, 0.05
