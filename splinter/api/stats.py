"""Petites fonctions statistiques sans dépendance : régression linéaire, moyennes glissantes."""

import math


def _solve(matrix: list[list[float]], rhs: list[list[float]]) -> list[list[float]]:
    """Résout M·X = R par élimination de Gauss avec pivot (petites matrices)."""
    n = len(matrix)
    m = [row[:] + r[:] for row, r in zip(matrix, rhs)]
    for c in range(n):
        pivot = max(range(c, n), key=lambda i: abs(m[i][c]))
        if abs(m[pivot][c]) < 1e-12:
            raise ValueError("matrice singulière")
        m[c], m[pivot] = m[pivot], m[c]
        div = m[c][c]
        m[c] = [v / div for v in m[c]]
        for i in range(n):
            if i != c and m[i][c]:
                f = m[i][c]
                m[i] = [v - f * w for v, w in zip(m[i], m[c])]
    return [row[n:] for row in m]


def ols(y: list[float], *xs: list[float]) -> dict | None:
    """Moindres carrés y = b0 + b1·x1 + ... : coefficients, statistiques t et R². None si trop peu de points."""
    n, k = len(y), len(xs) + 1
    if n < k + 10:
        return None
    rows = [[1.0, *vals] for vals in zip(*xs)]
    xtx = [[sum(r[i] * r[j] for r in rows) for j in range(k)] for i in range(k)]
    xty = [sum(r[i] * v for r, v in zip(rows, y)) for i in range(k)]
    identity = [[1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    try:
        inv = _solve(xtx, identity)
    except ValueError:
        return None
    b = [sum(inv[i][j] * xty[j] for j in range(k)) for i in range(k)]
    residuals = [v - sum(c * x for c, x in zip(b, r)) for r, v in zip(rows, y)]
    ss_res = sum(e * e for e in residuals)
    mean_y = sum(y) / n
    ss_tot = sum((v - mean_y) ** 2 for v in y)
    s2 = ss_res / (n - k)
    t = [b[i] / math.sqrt(s2 * inv[i][i]) if s2 * inv[i][i] > 0 else 0.0 for i in range(k)]
    return {"n": n, "b": b, "t": t, "r2": 1 - ss_res / ss_tot if ss_tot else 0.0}


def clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))
