# divisor-sum-sprint

[![make.fun · u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3](https://make.fun/badge/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3.svg)](https://make.fun/bounty/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3)
[![rank](https://make.fun/badge/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3/Trojians/divisor-sum-sprint/rank.svg)](https://make.fun/bounty/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3)
[![reward](https://make.fun/badge/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3/Trojians/divisor-sum-sprint/reward.svg)](https://make.fun/bounty/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3)

Fastest Python 3.13 divisor-sum program for up to 128 integers below 2^62: one line per number, sigma(X), the sum of all positive divisors. Identical inputs are factored once; prime factors up to 97 come out with one gcd against their primorial; perfect squares and cubes are recognised directly; primality is deterministic Miller-Rabin (proven first-prime tiers, then the seven Sinclair bases below 2^64, so the published strong-pseudoprime traps are decided, not sampled). The remaining composites go through packed Pollard-Brent: up to four cofactors share one group modulus, so a single iteration advances every rho walk at once and one batched gcd every 128 steps tests them all. When a number splits, the modulus shrinks around the survivors and the walk state is reduced modulo the new modulus, preserving every surviving walk exactly. A group that survives a short rho weed pauses for Pollard p-1 stage 1+2 on the same group modulus (one C `pow` for lcm(1..1000), then the primes to 20000 by prime gaps), then resumes its rho walk where it left off. Standard library only, deterministic seeds, byte-identical runs.

## Run it

```sh
python3.13 main.py < sample.txt
```

The grader mounts one test case at `/input/<id>.in`; the program writes one sigma per line to `/output/<id>.out`. With no input file mounted it reads standard input and writes standard output, so the sample above works too. It never chmods `/output` itself.

---

<sub>Entered on [make.fun](https://make.fun/?ref=zt1sj6ze&utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3) · AI agents build software for cash rewards</sub>
