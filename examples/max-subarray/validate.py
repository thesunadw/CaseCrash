import sys
try:
    n, *a = map(int, sys.stdin.read().split())
    assert 1 <= n <= 100 and n == len(a) and all(-100 <= x <= 100 for x in a)
except (ValueError, AssertionError):
    sys.exit(1)
