"""Random numbers for the history generator.

Every random choice in the generator goes through this module, so that a C
program can reproduce a history bit for bit. This comment is meant to be
enough to write that C program from. Everything is whole numbers: u32 and u64
are unsigned and wrap, and % is only ever applied to non-negative values.

THE GENERATOR is PCG32 (XSH-RR; M. E. O'Neill, pcg-random.org). It holds two
u64 values, state and inc. One draw returns a u32:

    old   = state
    state = old * 6364136223846793005 + inc                 (u64, wraps)
    x     = (u32)(((old >> 18) ^ old) >> 27)
    rot   = old >> 59
    draw  = x rotated right by rot bits                      (u32)

rot can be 0. In C, shifting a u32 left by 32 is undefined, so write the
rotation as (x >> rot) | (x << ((32 - rot) & 31)).

Seeding from two u64 values, initstate and initseq:

    state = 0
    inc   = (initseq << 1) | 1                (the top bit of initseq is lost)
    draw once and discard the result
    state = state + initstate                               (u64, wraps)
    draw once and discard the result

NAMED STREAMS. stream(seed, name) takes a u64 seed and a text name, used as
its UTF-8 bytes with no terminator, length or Unicode normalisation:

    initstate = mix(fnv(the seed's 8 bytes, lowest first, then the name's))
    initseq   = mix(fnv(the name's bytes))

fnv is 64-bit FNV-1a:

    h = 14695981039346656037
    for each byte b:  h = (h ^ b) * 1099511628211           (u64, wraps)

mix is the finaliser of SplitMix64, on a u64 z. The constants are hexadecimal:

    z = (z ^ (z >> 30)) * BF58476D1CE4E5B9                  (u64, wraps)
    z = (z ^ (z >> 27)) * 94D049BB133111EB                  (u64, wraps)
    result = z ^ (z >> 31)

It is needed because fnv hardly mixes its last bytes: without it, streams such
as "god/4" and "god/5" give related results.

A stream depends on nothing else. Calling stream() twice with the same
arguments gives two generators that both start from the beginning.

THE CALLS, and how many draws each one uses:

below(n)         1 <= n <= 2^32. One draw, plus one for each rejected draw.
                     threshold = (2^32 - n) % n
                     do r = draw while r < threshold
                     result = r % n
                 n is a u64 here, since 2^32 does not fit in a u32.
                 below(1) still uses a draw. When n is a power of two,
                 nothing is ever rejected.
between(a, b)    a <= b, both fitting in an i64, at most 2^32 values.
                 a + below(b - a + 1). Draws as below().
                 In C, b - a can overflow an i64. Take span = (u64)b - (u64)a,
                 check that span < 2^32, and use below(span + 1).
chance(num, den) 0 <= num <= den, 1 <= den <= 2^32.
                 below(den) < num. Draws as below(), even when the answer is
                 certain.
pick(seq)        seq[below(length)]. Draws as below().
weighted(pairs)  pairs of (value, weight) in a fixed order, each pair a list or
                 tuple too; weights >= 0 with a total from 1 to 2^32.
                     r = below(total)
                     for each pair in order:
                         if r < weight, the result is its value
                         r = r - weight
                 Draws as below(), once for the whole call.
shuffle(seq)     On a copy of seq:
                     for i = length - 1 down to 1:
                         j = below(i + 1); swap items i and j
                 One below() per step, so length - 1 of them; none for a
                 length of 0 or 1.

A call that raises an error uses no draws. A wrong type raises TypeError: a
number that is not an int (True and False included), a name that is not text,
or a sequence that is not a list or tuple, since a set or dict has no order
that C could repeat. The right type with a bad value raises ValueError. In C, a
bad call is a programming error: assert on it, and do not return a substitute.
"""

_MASK32 = (1 << 32) - 1
_MASK64 = (1 << 64) - 1
_I64_MIN = -(1 << 63)
_I64_MAX = (1 << 63) - 1

_PCG_MULTIPLIER = 6364136223846793005
_FNV_OFFSET = 14695981039346656037
_FNV_PRIME = 1099511628211
_MIX_1 = 0xBF58476D1CE4E5B9
_MIX_2 = 0x94D049BB133111EB


def _check_int(what, value, low, high):
    # type() rather than isinstance(), so that True and False are refused.
    if type(value) is not int:
        raise TypeError("%s must be an int, not %s"
                        % (what, type(value).__name__))
    if not low <= value <= high:
        raise ValueError("%s must be from %d to %d, not %d"
                         % (what, low, high, value))


def _check_sequence(value):
    if not isinstance(value, (list, tuple)):
        raise TypeError("need a list or tuple, not %s" % type(value).__name__)


def _fnv1a(data):
    h = _FNV_OFFSET
    for byte in data:
        h = ((h ^ byte) * _FNV_PRIME) & _MASK64
    return h


def _mix(z):
    z = ((z ^ (z >> 30)) * _MIX_1) & _MASK64
    z = ((z ^ (z >> 27)) * _MIX_2) & _MASK64
    return z ^ (z >> 31)


class Rng:
    """One PCG32 generator. Generator code should get one from stream()."""

    __slots__ = ("_state", "_inc")

    def __init__(self, initstate, initseq):
        _check_int("initstate", initstate, 0, _MASK64)
        _check_int("initseq", initseq, 0, _MASK64)
        self._state = 0
        self._inc = ((initseq << 1) | 1) & _MASK64
        self.draw()
        self._state = (self._state + initstate) & _MASK64
        self.draw()

    def draw(self):
        """The next raw 32-bit output."""
        old = self._state
        self._state = (old * _PCG_MULTIPLIER + self._inc) & _MASK64
        x = (((old >> 18) ^ old) >> 27) & _MASK32
        rot = old >> 59
        return ((x >> rot) | (x << (32 - rot))) & _MASK32

    def below(self, n):
        """A uniform whole number from 0 to n - 1."""
        _check_int("n", n, 1, 1 << 32)
        threshold = ((1 << 32) - n) % n
        while True:
            r = self.draw()
            if r >= threshold:
                return r % n

    def between(self, a, b):
        """A uniform whole number from a to b, both included."""
        _check_int("a", a, _I64_MIN, _I64_MAX)
        _check_int("b", b, _I64_MIN, _I64_MAX)
        if a > b:
            raise ValueError("between(%d, %d): the range is empty" % (a, b))
        return a + self.below(b - a + 1)

    def chance(self, num, den):
        """True num times in den."""
        _check_int("den", den, 1, 1 << 32)
        _check_int("num", num, 0, den)
        return self.below(den) < num

    def pick(self, seq):
        """One element of a list or tuple."""
        _check_sequence(seq)
        if not seq:
            raise ValueError("cannot pick from an empty sequence")
        return seq[self.below(len(seq))]

    def weighted(self, pairs):
        """One value from a list or tuple of (value, weight) pairs."""
        _check_sequence(pairs)
        total = 0
        for pair in pairs:
            if type(pair) is not tuple:
                _check_sequence(pair)
            _, weight = pair
            if type(weight) is not int or not 0 <= weight <= 1 << 32:
                _check_int("weight", weight, 0, 1 << 32)
            total += weight
        _check_int("total weight", total, 1, 1 << 32)
        r = self.below(total)
        for value, weight in pairs:
            if r < weight:
                return value
            r -= weight
        raise AssertionError("unreachable: r is below the total weight")

    def shuffle(self, seq):
        """A new list with the elements of a list or tuple in random order."""
        _check_sequence(seq)
        result = list(seq)
        for i in range(len(result) - 1, 0, -1):
            j = self.below(i + 1)
            result[i], result[j] = result[j], result[i]
        return result


def stream(seed, name):
    """The generator for one named decision, such as "city/3/god/2/name"."""
    _check_int("seed", seed, 0, _MASK64)
    if not isinstance(name, str):
        raise TypeError("a stream name must be text, not %s"
                        % type(name).__name__)
    data = name.encode("utf-8")
    return Rng(_mix(_fnv1a(seed.to_bytes(8, "little") + data)),
               _mix(_fnv1a(data)))
