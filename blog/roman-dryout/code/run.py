"""Run the complete comparison, then regenerate the plot and audit the outputs."""
from pathlib import Path
from runpy import run_path

if __name__ == "__main__":
    for stage in ("compare.py", "figure.py", "verify.py"):
        run_path(str(Path(__file__).with_name(stage)), run_name="__main__")
