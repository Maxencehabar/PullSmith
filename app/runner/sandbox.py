from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def temp_workspace() -> Iterator[Path]:
    """A throwaway directory per run. It isolates files between runs, it is not a security boundary."""
    with TemporaryDirectory(prefix="pullsmith-") as tmpdir:
        yield Path(tmpdir)
