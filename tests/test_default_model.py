"""The default model must be one the current agy CLI accepts (D118)."""

import inspect

from agy_mcp.config import DEFAULT_MODEL, Config
from agy_mcp.manager import JobManager
from agy_mcp.models import Job
from agy_mcp.server import agy_start

# `agy models` on agy 1.5.0, 2026-12-25.
CURRENT_AGY_MODELS = {
    f"{family}-{effort}"
    for family in ("gemini-helium", "gemini-4-hydrogen")
    for effort in ("low", "medium", "high", "xhigh")
}


def test_default_model_is_current_and_allowed():
    assert DEFAULT_MODEL in CURRENT_AGY_MODELS
    assert CURRENT_AGY_MODELS <= set(Config().model_allowlist)


def test_every_default_uses_the_one_constant():
    for func in (agy_start, JobManager.start):
        assert inspect.signature(func).parameters["model"].default == DEFAULT_MODEL
    assert Job.__dataclass_fields__["model"].default == DEFAULT_MODEL
