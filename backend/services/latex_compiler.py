import subprocess
import tempfile
import shutil
from pathlib import Path
import logging
from dataclasses import dataclass, field
from typing import Optional, List

logger = logging.getLogger(__name__)


@dataclass
class CompilationAttempt:
    attempt_number: int
    latex_code: str
    success: bool
    error_log: Optional[str] = None
    pdf_path: Optional[Path] = None
    used_error_feedback: bool = False


class CompilationError(Exception):
    def __init__(self, message: str, attempts: List[CompilationAttempt]):
        super().__init__(message)
        self.attempts = attempts

    def get_debug_report(self) -> str:
        """Generate a human-readable report of all failed attempts."""
        report = ["=" * 60, "LATEX COMPILATION FAILURE REPORT", "=" * 60]

        for attempt in self.attempts:
            report.append(f"\n--- Attempt {attempt.attempt_number} ---")
            report.append(f"Success: {attempt.success}")
            report.append(f"Used Error Feedback: {attempt.used_error_feedback}")
            report.append(f"\nLaTeX Code (first 2000 chars):\n{attempt.latex_code[:2000]}")
            if attempt.error_log:
                report.append(f"\nError Log (first 1000 chars):\n{attempt.error_log[:1000]}")

        return "\n".join(report)


class LaTeXCompiler:
    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries
        self.logger = logging.getLogger(__name__)
        self.attempts: List[CompilationAttempt] = []

    def compile_once(
        self, latex_code: str, output_filename: str, attempt_num: int
    ) -> CompilationAttempt:
        """Single compilation attempt. Returns CompilationAttempt with results."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            tex_file = temp_path / f"{output_filename}.tex"
            pdf_file = temp_path / f"{output_filename}.pdf"
            log_file = temp_path / f"{output_filename}.log"

            # Write LaTeX file
            tex_file.write_text(latex_code, encoding="utf-8")

            # Run pdflatex (twice for references/formatting)
            try:
                for _ in range(2):  # Two passes for proper formatting
                    result = subprocess.run(
                        [
                            "pdflatex",
                            "-interaction=nonstopmode",
                            "-halt-on-error",
                            f"-output-directory={temp_dir}",
                            str(tex_file),
                        ],
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )

                # Check if PDF was created
                if pdf_file.exists():
                    # Copy PDF to a persistent location before temp dir cleanup
                    # Use the output directory from config
                    from config import settings
                    persistent_pdf = settings.output_dir / f"{output_filename}_attempt_{attempt_num}.pdf"
                    shutil.copy(pdf_file, persistent_pdf)

                    return CompilationAttempt(
                        attempt_number=attempt_num,
                        latex_code=latex_code,
                        success=True,
                        pdf_path=persistent_pdf,
                    )
                else:
                    error_log = ""
                    if log_file.exists():
                        error_log = log_file.read_text(encoding="utf-8", errors="ignore")
                    else:
                        error_log = result.stdout + "\n" + result.stderr

                    return CompilationAttempt(
                        attempt_number=attempt_num,
                        latex_code=latex_code,
                        success=False,
                        error_log=error_log,
                    )

            except subprocess.TimeoutExpired:
                return CompilationAttempt(
                    attempt_number=attempt_num,
                    latex_code=latex_code,
                    success=False,
                    error_log="Compilation timed out after 60 seconds",
                )
            except FileNotFoundError:
                return CompilationAttempt(
                    attempt_number=attempt_num,
                    latex_code=latex_code,
                    success=False,
                    error_log="pdflatex not found. Please install texlive-latex-base",
                )
            except Exception as e:
                return CompilationAttempt(
                    attempt_number=attempt_num,
                    latex_code=latex_code,
                    success=False,
                    error_log=str(e),
                )

    def get_last_error(self) -> Optional[str]:
        """Get the error log from the last failed attempt."""
        if self.attempts and not self.attempts[-1].success:
            return self.attempts[-1].error_log
        return None

    def get_last_latex(self) -> Optional[str]:
        """Get the LaTeX code from the last attempt."""
        if self.attempts:
            return self.attempts[-1].latex_code
        return None

    def clear_attempts(self):
        """Clear the attempts history."""
        self.attempts = []

    def add_attempt(self, attempt: CompilationAttempt):
        """Add an attempt to the history."""
        self.attempts.append(attempt)
