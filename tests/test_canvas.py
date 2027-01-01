"""canvas 题型线上首猜通过率评测。

uv run pytest tests/test_canvas.py -m accuracy
"""

import pytest

from wulu_geetest_bypass.solver import solve_canvas


@pytest.mark.accuracy
@pytest.mark.asyncio
async def test_canvas_pass_rate(pass_rate):
    """线上首猜通过率：完整链路验证 (load -> decode/solve -> track -> verify)。"""
    await pass_rate(
        'canvas',
        0.6,
        lambda d: solve_canvas(d['question_path']),
        concurrency=3,
    )
