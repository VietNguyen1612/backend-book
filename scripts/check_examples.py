"""Check syntax without running arbitrary reference snippets."""

import re
import sys
from pathlib import Path


def main():
    count = errors = 0
    for page in [Path("start.md"), *Path("chapters").rglob("*.md")]:
        text = page.read_text(encoding="utf-8")
        for block in re.finditer(
            r"^```python\n(.*?)^```", text, re.MULTILINE | re.DOTALL
        ):
            count += 1
            try:
                compile(block[1], str(page), "exec")
            except SyntaxError as exc:
                errors += 1
                line = text.count("\n", 0, block.start(1)) + (exc.lineno or 1)
                print(f"{page}:{line}: {exc.msg}")
    print(f"{count} Python blocks, {errors} syntax errors")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
