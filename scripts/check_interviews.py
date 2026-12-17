"""Run the standalone answers from the implementation interview page."""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    page = Path("chapters/01-cs-fundamentals/practical-implementation-interviews.md")
    content = page.read_text(encoding="utf-8")
    sections = re.split(r"^## ", content, flags=re.MULTILINE)
    prompts = re.findall(r"^\| \[(.+?)\]\(#([^)]+)\) \|", sections[1], re.MULTILINE)
    answers = sections[2:-1]
    if len(prompts) != len(answers) or len(prompts) < 11:
        raise ValueError("Expected a linked solution for every interview prompt")
    with TemporaryDirectory() as directory:
        for (title, anchor), answer in zip(prompts, answers, strict=True):
            if answer.splitlines()[0] != title or anchor != title.lower().replace(
                " ", "-"
            ):
                raise ValueError(f"Mislinked interview question: {title}")
            (example,) = re.findall(
                r"^```python\n(.*?)^```", answer, re.MULTILINE | re.DOTALL
            )
            path = Path(directory, anchor + ".py")
            path.write_text(example, encoding="utf-8")
            print(f"Checking {title}", flush=True)
            subprocess.run(
                [sys.executable, "-I", str(path)], cwd=directory, timeout=10, check=True
            )
    print(f"Passed all {len(prompts)} interview answers.")


if __name__ == "__main__":
    main()
