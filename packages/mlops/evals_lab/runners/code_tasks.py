"""Code task runner with strict isolation of hidden tests from agent payloads."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class AgentCodePayload:
    """Sanitized task view exposed to the agent; never includes hidden tests."""

    task_id: str
    prompt: str
    starter_files: dict[str, str]
    public_tests: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CodeTask:
    task_id: str
    prompt: str
    starter_files: dict[str, str]
    public_tests: tuple[str, ...] = ()
    hidden_tests: tuple[str, ...] = field(default_factory=tuple, repr=False)

    def to_agent_payload(self) -> AgentCodePayload:
        """Return a sanitized payload stripped of all hidden test cases."""
        return AgentCodePayload(
            task_id=self.task_id,
            prompt=self.prompt,
            starter_files=dict(self.starter_files),
            public_tests=self.public_tests,
        )


@dataclass(frozen=True, slots=True)
class CodeTaskResult:
    task_id: str
    public_passed: int
    public_total: int
    hidden_passed: int
    hidden_total: int
    passed: bool
    error: str | None = None


CodeAgentFn = Callable[[AgentCodePayload], dict[str, str]]
TestVerifierFn = Callable[[dict[str, str], str], bool]


def default_python_verifier(files: dict[str, str], test_expr: str) -> bool:
    """Execute a pure-Python test expression in an isolated dict."""
    namespace: dict[str, object] = {}
    for filename in sorted(files):
        if filename.endswith(".py"):
            code = compile(files[filename], filename, "exec")
            exec(code, namespace)  # noqa: S102
    test_code = compile(test_expr, "<eval-test>", "exec")
    exec(test_code, namespace)  # noqa: S102
    return True


class CodeTaskRunner:
    """Runs coding tasks ensuring hidden tests are never leaked to the agent."""

    def __init__(self, verifier: TestVerifierFn | None = None) -> None:
        self._verifier = verifier or default_python_verifier

    def run_task(self, task: CodeTask, agent_fn: CodeAgentFn) -> CodeTaskResult:
        payload = task.to_agent_payload()
        submitted_files = agent_fn(payload)

        pub_passed, pub_err = self._run_tests(submitted_files, task.public_tests)
        hid_passed, hid_err = self._run_tests(submitted_files, task.hidden_tests)
        all_passed = (
            pub_passed == len(task.public_tests)
            and hid_passed == len(task.hidden_tests)
            and pub_err is None
            and hid_err is None
        )
        return CodeTaskResult(
            task_id=task.task_id,
            public_passed=pub_passed,
            public_total=len(task.public_tests),
            hidden_passed=hid_passed,
            hidden_total=len(task.hidden_tests),
            passed=all_passed,
            error=pub_err or hid_err,
        )

    def _run_tests(
        self, files: dict[str, str], tests: tuple[str, ...]
    ) -> tuple[int, str | None]:
        passed = 0
        first_error: str | None = None
        for test_expr in tests:
            try:
                if self._verifier(files, test_expr):
                    passed += 1
            except Exception as exc:
                if first_error is None:
                    first_error = f"{type(exc).__name__}: {exc}"
        return passed, first_error
