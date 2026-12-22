import random, sys
r = random.Random(int(sys.argv[1]))
n = r.randint(4, 30)
# Deliberately includes all-negative inputs, a common boundary case.
a = [r.randint(-30, -1) if int(sys.argv[1]) % 2 == 0 else r.randint(-30, 30) for _ in range(n)]
print(n)
print(*a)
