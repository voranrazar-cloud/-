"""Finite ledger arithmetic shared by physical and planar trial operations.
A float ledger rejects a change it cannot represent, rather than inventing mass.
The tolerance is numerical policy, not physical accuracy or an energy law.
"""
import math

TRANSFER_RTOL = 1e-6


def checked_delta(stock: float, delta: float) -> float:
    if not math.isfinite(stock) or stock < 0 or not math.isfinite(delta):
        raise ValueError('invalid stock or delta')
    result = stock + delta
    if not math.isfinite(result) or result < 0:
        raise ArithmeticError('stock overflow or underflow')
    if not math.isclose(result-stock, delta, rel_tol=TRANSFER_RTOL):
        raise ArithmeticError('transfer below inventory precision')
    return result


def transfer(source: float, sink: float, amount: float) -> tuple[float, float]:
    if not math.isfinite(amount) or amount < 0 or amount > source:
        raise ValueError('invalid transfer amount')
    return checked_delta(source, -amount), checked_delta(sink, amount)


def debit_energy(available: float, used: float) -> float:
    if not math.isfinite(used) or used < 0:
        raise ArithmeticError('invalid energy debit')
    # Division then multiplication can round the full budget one ULP upward.
    if used > available and used <= math.nextafter(available, math.inf):
        used = available
    return checked_delta(available, -used)


def rate_bound(*factors: float) -> float:
    """Nonnegative rate integral: zero time/rate is exactly zero.
    Positive overflow is an unbounded cap, never an actual transfer amount.
    """
    if not all(math.isfinite(x) and x >= 0 for x in factors):
        raise ValueError('invalid rate factors')
    if any(x == 0 for x in factors):
        return 0.
    # Multiply in exponent space to avoid intermediate overflow/underflow.
    m, e = 1., 0
    for x in factors:
        f, k = math.frexp(x)
        m, j = math.frexp(m*f)
        e += k+j
    try:
        return math.ldexp(m,e)
    except OverflowError:
        return math.inf
