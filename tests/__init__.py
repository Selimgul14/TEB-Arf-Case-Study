"""Makes `tests` a package: `from tests.fakes import FakeLLM` works everywhere, and a bare
`pytest` puts the repository root on sys.path, so it finds `nl2sql` like `python -m pytest` does.
"""
