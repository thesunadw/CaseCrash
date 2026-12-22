# Contributing

1. Fork and create a small focused branch.
2. Add a reproducible test for a bug or feature.
3. Run `python -m unittest discover -s tests -v`.
4. Explain the behavior change and limitations in the PR.

Please avoid submitting private contest inputs, secrets, or untrusted binaries. For failures include a minimal generator, reference, candidate, configuration and seed if possible. New reducers should preserve input grammar and have tests for invalid input and budget limits.
