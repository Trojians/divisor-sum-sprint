"""Divisor Sum Sprint: sigma(X) for up to 128 integers below 2^62.

Strategy, cheapest first, whole batch in view:
  * identical inputs are factored once;
  * prime factors up to 97 come out with one gcd against their
    primorial, then trial division of the (squarefree) gcd names them;
  * perfect squares and cubes are recognised directly, so prime
    powers skip the search;
  * primality is deterministic Miller-Rabin: proven first-prime tiers
    for smaller numbers, then the seven Sinclair bases that decide
    every number below 2^64;
  * the remaining composites go through packed Pollard-Brent: up to
    four cofactors share one group modulus, so a single iteration
    y = y^2 + c (mod M) advances every number's rho walk at once and
    one batched gcd every 128 steps tests them all.  When a number
    splits, its pieces stay in the group (or leave it if prime) and
    the modulus shrinks around the survivors; the walk state is
    reduced modulo the new modulus, which preserves every surviving
    walk exactly, so no progress is ever restarted.  A polynomial
    that closes a cycle without a factor is retried with a new
    constant.  Seeds are fixed, so runs are byte-identical;
  * a group that survives a short rho weed (small factors found)
    pauses for Pollard p-1 stage 1+2 on the same group modulus
    (one C pow for lcm(1..1000), then the primes to 20000 by prime
    gaps, batched gcds), then resumes its rho walk where it left
    off: a prime factor p with p-1 smooth enough is caught here
    far cheaper than by rho steps.

I/O: reads the single <id>.in file in MAKEFUN_INPUT_DIR (fallback
/input) and writes <id>.out in MAKEFUN_OUTPUT_DIR (fallback
/output), mode 0644; the output directory itself is never chmod'ed.
With no input file mounted it reads stdin and writes stdout.
"""

import os
import sys
from math import gcd, isqrt

SMALL = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47,
         53, 59, 61, 67, 71, 73, 79, 83, 89, 97)

PRIMORIAL = 1
for _p in SMALL:
    PRIMORIAL *= _p

# Deterministic Miller-Rabin bases below 2^64 (Sinclair).
BASES_BIG = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)

GROUP = 4          # cofactors sharing one packed modulus
BLOCK = 128        # rho steps between batched gcds
QLIM = 1 << 768    # reduce the difference product past this size
WEED_R = 512       # rho phases up to this r run before p-1
PM1_B2 = 20000     # p-1 stage 2 prime bound (stage 1 bound 1000)


def is_prime(n):
    """Deterministic for n < 2^64.  Caller guarantees n has no prime
    factor <= 97 and n >= 10201 (smaller leftovers are prime)."""
    if n < 25326001:
        bases = (2, 3, 5)
    elif n < 3215031751:
        bases = (2, 3, 5, 7)
    elif n < 2152302898747:
        bases = (2, 3, 5, 7, 11)
    elif n < 3474749660383:
        bases = (2, 3, 5, 7, 11, 13)
    else:
        bases = BASES_BIG
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    nm1 = n - 1
    for a in bases:
        a %= n
        if a == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == nm1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == nm1:
                break
        else:
            return False
    return True


def classify(m, idx, scale, fac, work):
    """Route one cofactor m (no prime factor <= 97, m > 1): prime
    factors land in fac[idx] as (prime, exponent) pairs, composite
    leftovers in work as (m, idx, scale).  scale multiplies the
    exponent of every prime factor of m (for squares/cubes)."""
    r = isqrt(m)
    if r * r == m:
        classify(r, idx, scale * 2, fac, work)
        return
    if m < 10201 or is_prime(m):
        fac[idx].append((m, scale))
        return
    if m.bit_length() > 30:
        c = round(m ** (1.0 / 3.0))
        while c * c * c > m:
            c -= 1
        while (c + 1) * (c + 1) * (c + 1) <= m:
            c += 1
        if c * c * c == m:
            classify(c, idx, scale * 3, fac, work)
            return
    work.append((m, idx, scale))


def solve_group(items, c, fac, retry, state=None, budget_r=0):
    """Packed Pollard-Brent over items [(m, idx, scale), ...], all
    composite.  Split pieces are classified in place; an item whose
    polynomial closes without a factor goes to retry.  With budget_r
    set, pauses between Brent phases once r passes it and returns
    (survivors, (mod, y, r)) so the walk can resume later; otherwise
    returns (items, None) with items empty."""
    if state is None:
        mod = 1
        for m, _idx, _scale in items:
            mod *= m
        y = 2
        r = 1
    else:
        mod, y, r = state
    while items:
        if budget_r and r > budget_r:
            return items, (mod, y, r)
        x = y
        for _ in range(r):
            y = (y * y + c) % mod
        k = 0
        while k < r and items:
            ys = y
            q = 1
            b = BLOCK if r - k > BLOCK else r - k
            for _ in range(b):
                y = (y * y + c) % mod
                q *= x - y
                if q > QLIM or q < -QLIM:
                    q %= mod
            k += b
            g = gcd(q, mod)
            while g > 1 and items:
                # If some item is fully caught by the product, first
                # replay the block to isolate the earliest single
                # difference that catches anything: a full catch by
                # one difference is a failed polynomial, but a full
                # catch spread over several differences still splits.
                if any(gcd(g, m) == m for m, _i, _s in items):
                    yy = ys
                    g1 = 1
                    while g1 == 1:
                        yy = (yy * yy + c) % mod
                        g1 = gcd(x - yy, mod)
                    g = g1
                new_items = []
                new_mod = mod
                for m, idx, scale in items:
                    d = gcd(g, m)
                    if d == 1:
                        new_items.append((m, idx, scale))
                    elif d == m:
                        retry.append((m, idx, scale))
                        new_mod //= m
                    else:
                        sub = []
                        classify(d, idx, scale, fac, sub)
                        classify(m // d, idx, scale, fac, sub)
                        prod = 1
                        for mm, ii, ss in sub:
                            prod *= mm
                            new_items.append((mm, ii, ss))
                        new_mod = new_mod // m * prod
                items = new_items
                mod = new_mod
                if not items:
                    break
                y %= mod
                x %= mod
                ys %= mod
                q %= mod
                g = gcd(q, mod)
        r <<= 1
    return items, None


def extract(items, mod, g, fac):
    """Extract the splits a gcd g reveals.  An item fully caught by g
    (gcd(g, m) == m) stays for rho; split pieces are classified and
    composite pieces stay in the group with the modulus shrunk."""
    new_items = []
    new_mod = mod
    changed = False
    for m, idx, scale in items:
        d = gcd(g, m)
        if d == 1 or d == m:
            new_items.append((m, idx, scale))
        else:
            changed = True
            sub = []
            classify(d, idx, scale, fac, sub)
            classify(m // d, idx, scale, fac, sub)
            prod = 1
            for mm, ii, ss in sub:
                prod *= mm
                new_items.append((mm, ii, ss))
            new_mod = new_mod // m * prod
    return new_items, new_mod, changed


_PM1_TABLE = None


def _pm1_table():
    """(stage-2 primes, lcm(1..1000)), built lazily by an odd sieve."""
    global _PM1_TABLE
    if _PM1_TABLE is None:
        n = PM1_B2
        size = (n + 1) // 2
        sieve = bytearray(b"\x01") * size
        sieve[0] = 0
        i = 3
        while i * i <= n:
            if sieve[i // 2]:
                start = i * i // 2
                sieve[start::i] = b"\x00" * len(sieve[start::i])
            i += 2
        primes = [2] + [2 * j + 1 for j in range(1, size) if sieve[j]]
        lcm = 1
        for p in primes:
            if p > 1000:
                break
            pe = p
            while pe * p <= 1000:
                pe *= p
            lcm *= pe
        _PM1_TABLE = ([p for p in primes if p > 1000], lcm)
    return _PM1_TABLE


def pollard_pm1(items, mod, fac):
    """Pollard p-1 stage 1+2 over the group modulus.  Returns the
    surviving items and the (possibly shrunk) modulus; whatever it
    cannot split is left for the resumed rho walk."""
    primes, lcm = _pm1_table()
    a = pow(2, lcm, mod)
    g = gcd(a - 1, mod)
    if g == mod:
        return items, mod
    if g > 1:
        items, mod, _changed = extract(items, mod, g, fac)
        if not items:
            return items, mod
        a %= mod
    if not primes:
        return items, mod
    b = pow(a, primes[0], mod)
    q = b - 1
    gap_pow = {}
    prev = primes[0]
    for i, p in enumerate(primes[1:], 1):
        gap = p - prev
        prev = p
        ag = gap_pow.get(gap)
        if ag is None:
            ag = pow(a, gap, mod)
            gap_pow[gap] = ag
        b = b * ag % mod
        q *= b - 1
        if q > QLIM or q < -QLIM:
            q %= mod
        if i & 127 == 127:
            g = gcd(q, mod)
            if g == mod:
                return items, mod
            if g > 1:
                items, mod, changed = extract(items, mod, g, fac)
                if not items:
                    return items, mod
                if changed:
                    a %= mod
                    b %= mod
                    gap_pow = {k: v % mod for k, v in gap_pow.items()}
                q = 1
    g = gcd(q, mod)
    if 1 < g < mod:
        items, mod, _changed = extract(items, mod, g, fac)
    return items, mod


def factor_batch(xs):
    """Return [sigma(x) for x in xs]; xs are distinct."""
    fac = [[] for _ in xs]
    work = []
    for idx, n in enumerate(xs):
        m = n
        g = gcd(m, PRIMORIAL)
        if g > 1:
            for p in SMALL:
                if g % p == 0:
                    e = 0
                    while m % p == 0:
                        m //= p
                        e += 1
                    fac[idx].append((p, e))
                    g //= p
                    if g == 1 or m == 1:
                        break
        if m > 1:
            classify(m, idx, 1, fac, work)
    c = 7
    while work:
        work.sort(key=lambda t: -t[0])
        ngroups = (len(work) + GROUP - 1) // GROUP
        base, extra = divmod(len(work), ngroups)
        retry = []
        pos = 0
        for gi in range(ngroups):
            size = base + (1 if gi < extra else 0)
            grp = work[pos:pos + size]
            pos += size
            cc = c + 6 * gi
            grp, state = solve_group(grp, cc, fac, retry,
                                     budget_r=WEED_R)
            if state is not None and grp:
                mod, y, r = state
                grp, mod = pollard_pm1(grp, mod, fac)
                if grp:
                    solve_group(grp, cc, fac, retry,
                                state=(mod, y % mod, r))
        work = retry
        c += 500
    out = []
    for pairs in fac:
        if len(pairs) == 1 and pairs[0][1] == 1:
            out.append(pairs[0][0] + 1)
            continue
        counts = {}
        for p, e in pairs:
            counts[p] = counts.get(p, 0) + e
        sigma = 1
        for p, e in counts.items():
            if e == 1:
                sigma *= p + 1
            elif e == 2:
                sigma *= p * p + p + 1
            else:
                sigma *= (p ** (e + 1) - 1) // (p - 1)
        out.append(sigma)
    return out


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    try:
        for nm in os.listdir(in_dir):
            if nm.endswith(".in"):
                name = nm
                break
    except OSError:
        pass
    if name is not None:
        with open(os.path.join(in_dir, name), "rb") as fh:
            data = fh.read()
    else:
        data = sys.stdin.buffer.read()
    nums = list(map(int, data.split()))
    xs = nums[1:1 + nums[0]] if nums else []
    uniq = list(dict.fromkeys(xs))
    sig = dict(zip(uniq, factor_batch(uniq))) if uniq else {}
    text = "".join(str(sig[x]) + "\n" for x in xs)
    if name is not None:
        path = os.path.join(out_dir, name[:-3] + ".out")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            os.fchmod(fd, 0o644)
            os.write(fd, text.encode())
        finally:
            os.close(fd)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
