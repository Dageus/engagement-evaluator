from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def _load_group_package():
    """
    Dynamically load the `src/group-13` package as `group_13`.

    The directory name contains a dash, which is not a valid Python
    identifier, so we load it via importlib and expose it under the
    module name `group_13`.
    """
    root = Path(__file__).resolve().parent
    pkg_path = root / "src" / "group-13"
    init_path = pkg_path / "__init__.py"

    if not init_path.is_file():
        raise RuntimeError(f"Could not find package __init__ at {init_path}")

    # Ensure the package directory is on sys.path so internal imports
    # like `from audio import ...` in the session module work.
    pkg_dir_str = str(pkg_path)
    if pkg_dir_str not in sys.path:
        sys.path.insert(0, pkg_dir_str)

    spec = importlib.util.spec_from_file_location(
        "group_13",
        init_path,
        submodule_search_locations=[pkg_dir_str],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Failed to create spec for group_13 package")

    module = importlib.util.module_from_spec(spec)
    sys.modules["group_13"] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    """
    Root entrypoint: delegate to the session main function
    exposed by `src/group-13/__init__.py`.
    """
    group_pkg = _load_group_package()

    if not hasattr(group_pkg, "main"):
        raise RuntimeError("group_13 package does not expose `main`")

    return int(group_pkg.main())


if __name__ == "__main__":
    raise SystemExit(main())
