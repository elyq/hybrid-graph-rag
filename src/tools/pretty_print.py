"""Pretty print utility functions for console output."""

import functools
import time
import logging
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

# ==============================================================================
# ANSI color codes


class _Color:
    """ANSI color codes for terminal output."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    CYAN = "\033[36m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    MAGENTA = "\033[35m"
    BLUE = "\033[34m"
    WHITE = "\033[37m"


# ==============================================================================
# Banner (existing)


def banner(text: str = "", width: int = 60, s: str = "=") -> str:
    """Generate a banner string with centered text.

    Args:
        text (str): The text to center in the banner.
        width (int): The total width of the banner.

    Returns:
        str: The formatted banner string.
    """
    if not text:
        return s * width
    else:
        text = f" {text} "
        side_length = (width - len(text)) // 2
        if side_length < 0:
            return text.strip()
        left_side = s * side_length
        right_side = s * (width - len(left_side) - len(text))
        return "\n" + f"{left_side}{text}{right_side}"


# ==============================================================================
# Pipeline Logger


class PipelineLogger:
    """
    Centralized, colored pipeline output.

    Replaces ad-hoc print() calls with consistent formatting.
    Uses ANSI colors — no emoji, no special symbols.

    Usage:
        log = PipelineLogger("Naive RAG")
        log.section("Preprocessing")
        log.config("model", "gpt-4o")
        log.step(1, 4, "Embedding")
        log.result("nodes embedded", 1234)
        log.success("Pipeline complete")
        log.warning("Skipping step")
    """

    def __init__(self, pipeline_name: str, width: int = 70):
        self.pipeline_name = pipeline_name
        self.width = width

    def header(self) -> None:
        """Print pipeline header banner."""
        line = "=" * self.width
        print(f"\n{_Color.BOLD}{_Color.CYAN}{line}")
        print(f"  {self.pipeline_name}")
        print(f"{line}{_Color.RESET}")

    def section(self, title: str) -> None:
        """Print a section separator."""
        print(f"\n{_Color.BOLD}{_Color.BLUE}--- {title} ---{_Color.RESET}")

    def step(self, n: int, total: int, name: str) -> None:
        """Announce a pipeline step."""
        print(f"\n{_Color.BOLD}{_Color.CYAN}[{n}/{total}] {name}{_Color.RESET}")

    def config(self, key: str, value: Any) -> None:
        """Print a configuration key-value pair."""
        print(f"  {_Color.DIM}{key}:{_Color.RESET} {value}")

    def config_dict(self, items: Dict[str, Any]) -> None:
        """Print multiple config values."""
        for key, value in items.items():
            if value is not None:
                self.config(key, value)

    def result(self, key: str, value: Any) -> None:
        """Print a result metric."""
        if isinstance(value, float):
            print(f"  {_Color.GREEN}{key}:{_Color.RESET} {value:.4f}")
        else:
            print(f"  {_Color.GREEN}{key}:{_Color.RESET} {value}")

    def result_dict(self, items: Dict[str, Any], indent: int = 2) -> None:
        """Print multiple result values, recursing into nested dicts."""
        prefix = " " * indent
        for key, value in items.items():
            if isinstance(value, dict):
                print(f"{prefix}{_Color.GREEN}{key}:{_Color.RESET}")
                self.result_dict(value, indent=indent + 2)
            elif isinstance(value, float):
                print(f"{prefix}{_Color.GREEN}{key}:{_Color.RESET} {value:.4f}")
            elif value is not None:
                print(f"{prefix}{_Color.GREEN}{key}:{_Color.RESET} {value}")

    def success(self, msg: str) -> None:
        """Print a success message."""
        print(f"{_Color.GREEN}[OK] {msg}{_Color.RESET}")

    def warning(self, msg: str) -> None:
        """Print a warning message."""
        print(f"{_Color.YELLOW}[!] {msg}{_Color.RESET}")

    def error(self, msg: str) -> None:
        """Print an error message."""
        print(f"{_Color.RED}[ERROR] {msg}{_Color.RESET}")

    def info(self, msg: str) -> None:
        """Print an info message."""
        print(f"{_Color.DIM}{msg}{_Color.RESET}")

    def ablation_header(self, idx: int, total: int, label: str) -> None:
        """Print an ablation iteration header."""
        line = "=" * self.width
        print(f"\n{_Color.BOLD}{_Color.MAGENTA}{line}")
        print(f"  ABLATION [{idx}/{total}]: {label}")
        print(f"{line}{_Color.RESET}")

    def ablation_summary(self, results: Dict[str, Any]) -> None:
        """Print a generic ablation summary from result bodies."""
        self.section(f"ABLATION SUMMARY: {self.pipeline_name}")
        for config_key, result in results.items():
            body = result.body if hasattr(result, "body") else {}
            print(f"\n{_Color.BOLD}{config_key}:{_Color.RESET}")
            self.result_dict(body)

    def elapsed(self, label: str, seconds: float) -> None:
        """Print elapsed time for an operation."""
        print(f"  {_Color.DIM}{label}:{_Color.RESET} {seconds:.2f}s")


# ==============================================================================
# Pipeline Step Decorator


def pipeline_step(
    step_name: str, step_num: Optional[int] = None, total_steps: Optional[int] = None
):
    """
    Decorator that wraps a pipeline step method with:
    - Step announcement (with optional numbering)
    - Elapsed time reporting
    - Returns the elapsed time alongside the result

    Usage:
        @pipeline_step("Preprocessing", step_num=1, total_steps=4)
        def _run_preprocessing(self):
            ...
            return result

        # Prints:
        #   [1/4] Preprocessing
        #   ... (method runs) ...
        #   Preprocessing: 2.34s
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if step_num and total_steps:
                print(
                    f"\n{_Color.BOLD}{_Color.CYAN}[{step_num}/{total_steps}] {step_name}{_Color.RESET}"
                )
            else:
                print(f"\n{_Color.BOLD}{_Color.CYAN}> {step_name}{_Color.RESET}")

            start = time.time()
            result = func(*args, **kwargs)
            elapsed = time.time() - start

            print(f"  {_Color.DIM}{step_name}:{_Color.RESET} {elapsed:.2f}s")
            return result, elapsed

        return wrapper

    return decorator
