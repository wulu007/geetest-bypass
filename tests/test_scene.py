from typing import cast

import pytest

from wulu_geetest_bypass import Geetest
from wulu_geetest_bypass._type import CanvasPayload
from wulu_geetest_bypass.parser import ScenePacket, decode_scene
from wulu_geetest_bypass.solver import solve_canvas
from wulu_geetest_bypass.solver.canvas import (
    CanvasAction,
    CanvasPoint,
    find_ball_cup,
    find_maze_path,
    find_stroke_stops,
)
from wulu_geetest_bypass.solver.canvas._geom import point_in_layer
from wulu_geetest_bypass.track import PointerType, TrackType, gen_canvas_track

SAMPLE_QUESTION_PATH = (
    'ApEEAACgLgAA7dhtbFNVGAfwc/q22tGXtSPA6uYmyTY3TQva+gaRqVv3wbFuXRTiyEogWWAmQx3iiLJu5R1lxC1GkISED1MUzSBETfjgVHRTIyYk+mlKRiIxLEw/'
    'mGiISa3n/y/ZNSPZSM02OEuWX++97bn3nPs8z7n3yG7rkGlUih6P9bfxse+/GqysKEulUgfaVyfzpBROuxgsTCwXImFNLRM7pdhzpdluEkKY0///apnC4ebF4htpl1K'
    'WFF+TwhcPRevDLfktvvpQqN6X/hCuj4bivnh+NByO2kakECPyUunPS2xC/c1vhtPdGZZjpT/dGt3RaDS3Dapmp6cDd1OgNhKMeWLuSCAQcac/BCO1gSZ3k6c2GKzVNV'
    'uj0WjmSM3OdXxgLR91iBNy2JG0dMukpUdeL9LXfHPoaheAMIiD/RKeoaelcT++dtVZOsOzpZwBbLaD99neL/SYCZ6lu+jXPN5LYwCzgwdt3wtqwEawAxyR8CN6gU7Q/'
    'SY4QE/Tt+jf/N4leo6+Rw/SF8DT4BFQDCwWw0hvAR+yR7/S4+zxEN1Lz/P4G5JD3zjDoTdZFQtKFAXVivJWxQP70Orj78DVn8Lm7+Dmb+FLH8MeyR8ckiuV/bJcuVvu'
    'UG5nwDzHy45fgI0jsGYQPtQPKzoURVHFD84CpfkmY5o3bdTpVC6qUizdoAh0KR49jDNHTsGGz+C6L+Gms3Dr27BbYqj2yYXKPXKVsrMHx9tPwvVD8JnPYd0n8LEBGGI'
    'K3YP7X4ge5y1X5HjRDdM0EqkQm2uNifEF/ZOeYFN9dEwaE28beAK4FV6cogI8CZpBB3iN8T5Ah+iP9He6l7fiOH2TJuhlfu88PUOP0p10M2icKq/sHBjWojXgIDt4jv'
    '5FT3IgjtDL3M+AFK8wvVZkYw5IWUTCIY7J1B0Xzdsuml/WM4CeAfQMoGcAPQPcLjPADd8C/lh81D//33VSTse0f4Hqk3CZs3j+HLAQLAXLwEpQB57F3d6Era1gl8TeP'
    'gbZYXqA+7sY6064HhESY93AzgeZzdgqBG4gs9LJCSfmjat+2zwOlX4XBqrPZcpGc4cYR70uy3xOI8mkyMl+28bcKAH3gYfF5BBuAC24MW3Y6gRJpkIvY/l1Y2q8yKrOD'
    'FnLKQ9UYef9hgzxGzLEPFvVaOZP7bpi64qtK7au2Lpiz7mKfeOnbMfALVCzJzJlxDUrp8+EpZwclpmSLSeXbAZTK1+cJUu2ZDxKlmwz36Ox/SoYZ7XZgGiNGeKd0Z8p2'
    'absl+zrQ50/3a/yvLm4N0sQyGUeJBBaqcIqRl0RJjTQWozRuZPZ6uXo2Dmx5XDUsMrQibf8NizatICGuxTVOBZapKjMU5xy5Sqv+HFFlpvMMF7HuB/NvevC9ZWig0F0c'
    'AU6WIO+NKJn8bvxxo7udhRwwcjLdQMb14nQ/nZc9RYs5G1Ej9YgaZ8Cq3AsjDXTCvygCJeVj1Zscjbzc8oEqWTkYme1mPwgsg60GfIk+Z88yeRHF3gejLn4dGR4VmLdD'
    'oGyqdLEnN004SOB93950tZVW1dtXbV11dZVe45V7d1S/AM='
)


def test_decode_scene_tape():
    sc = decode_scene(SAMPLE_QUESTION_PATH)
    assert isinstance(sc, ScenePacket)
    assert (sc.w, sc.h) == (320, 220)
    assert sc.bg == '#efebe1'
    assert sc.render_mode == 'tape'
    assert sc.interaction == {'mode': 'tap'}
    assert sc.anim is not None
    assert sc.anim['fps'] == 24
    assert sc.anim['frame_count'] == 202
    assert len(sc.dyn) == 8
    assert sc.tape is not None and len(sc.tape) == 8
    assert sc.tape[0][0].base is not None
    assert sc.tape[0][0].frames[0] == (100, 0, 0, 100, 2481, 1647)
    assert sc.tape[0][0].frames[-1] == (0, 0, 0, 0, 0, 0)
    assert sc.tape[2][0].frames[-1] == (100, 0, 0, 100, 1594, 1742)


def test_decode_scene_invalid():
    with pytest.raises(ValueError):
        decode_scene('')


def test_solve_canvas_ball_cup():
    sc = decode_scene(SAMPLE_QUESTION_PATH)
    action = solve_canvas(sc)
    assert isinstance(action, CanvasAction)
    assert action.kind == 'tap'
    assert len(action.points) == 1
    assert action == find_ball_cup(sc)
    assert solve_canvas(SAMPLE_QUESTION_PATH) == action
    pt = action.points[0]
    # Physical cup tracking follows the ball-covering cup to ~ (69.8, 134.8) on 320x220
    assert 0.18 <= pt.x <= 0.26
    assert 0.55 <= pt.y <= 0.70
    assert action.to_userresponse() == {'kind': 'tap', 'point': [pt.x, pt.y, 0]}


SAMPLE_BEE_QUESTION_PATH = (
    'AlUEAAAnOwAA7ZhfSFtXHMfPUeP9o23UJN7kepPcove2uUnU2mriv5g2Jp3a/OuIQ9kYw71M2AZlW5/Ksk5ckVK61jphUmQPvk2K9GXgilhY+7CHsZcJy5yDPQwHNow'
    'yWPeQJeeeQdtx7tiDNhknED73d785f76HX3K/BH5g2qjKQ3DJUvvw15/+/OO3nS9ChULBqx3dunv+w5t1hyFYheKMP8c1jp7oi4pjzJC3NQLG2iJh71kmJp7sE5d9c3VF'
    'MRiVxrghT1GMt50qilxMOhkUtzQD8ZHHYNotbZVtPItHeltPFUdGwh48ctlHFquAYM16c5yl77jaD44rll5rb5cyALpU5OUXOWslLjojr9qI2113GYhbToNp113fNhG9z'
    'MhkseTlZ1fWSvCy0bRjIy6aa7wqELc732Ag3jYbTDvfsGYlesk1ksWSl/WGHRvByxy7JxAXXWGWHMTtbpsMxMc1BtNumzaaiV5WGLJY8jJbuycQvKz4FyXiopu+r5zk7W'
    'oG4oJmMO1jbVcketn0kcWSl8+8ixLBy7K87SY3tvvKEfLX22kgXnMaTPvIedtF9LLuJoslL0uubTfBy4KY54mLrjlu1RO3uysYiLOCwbS7wiZH9LLmIIslL9ftef6fXmYg'
    '+OiHaVM13Nh7E4AaAEAV0Gkqvu9N2+HvVSYI4Wn52AWm3aa6RYVXOLfDpjB+1t+syA6VU3lZbFblO/BfPlEL0Os54wEE4AHcMuct5bGf/4bLMIx5GjP0DAcQ52AfZg9mF'
    '+IV2Il4FfpwreG6DfEalDElxOvQjtmMOA8bcK1zAfL4Po/r2mdY8xTL92Q7bkCdH+v04lrBtRvXAqYZ3zfhugqzHtOKKWK2Yao3dfpuPM0Ka8TIezreQThzHmHkLYT4NMK'
    'LryO89DLCq+MIUwmEN15AeFvv4nf1Zr0QRLiot+pFvVPfby8Dt+apJ2F5Te+EVxBaJhBaMwietN5FYwi9UYShIf2U+hHGAgjpE/rxdCBM+J9EJXTB/eIP6X34uVBgK7F/'
    'KSgo/qcoBtYj8jcQmIPezoicrE/WRdzeDnOgIeDrGHan6lL1w7Kvk+ZRmkdpHqV5lOZRmkcpKCgo9jGP3oHgULui9osRPsL1OxTlkP+wX1UGHMPcMD8gqvT/UZpHaR6le'
    'ZTmUZpHKSgoKPYvjzaxyaljpaR3FLDWv69oAqUJlCZQmkBpAqUJlIKCgmLfEuglGP66GjCTLeOeVCAWDSa1jDTBTjCZlqQnGghEPcmWDFO8IWW0ZDAaC6Q84y2TzCQ7LqW'
    '0WDAY01LSeHipOi3ElZHuwcHuESUupJk0G7ePqIM93SFlVEgw59hz9oQ62hMK9YyqCXuxZBLCqBLq7hlUR+xxNl1ekXfHVmEPl+/MP1bAlvXjvastSuV7kl9qn0gHfSJL'
    'Wo6rsIb7VPueO+hjyrqy1ufruuAsWA7a9aqQ5ysu6j7k6cOVgoKibHAZglkelq6yXRsK+As='
)


def test_solve_canvas_bee_stroke():
    sc = decode_scene(SAMPLE_BEE_QUESTION_PATH)
    action = solve_canvas(sc)
    assert isinstance(action, CanvasAction)
    assert action.kind == 'drag'
    assert action == find_stroke_stops(sc)
    expected = (
        CanvasPoint(round(100.4 / 320, 4), round(139.2 / 240, 4)),
        CanvasPoint(round(271.9 / 320, 4), round(180.4 / 240, 4)),
        CanvasPoint(round(270.2 / 320, 4), round(62.2 / 240, 4)),
        CanvasPoint(round(192.0 / 320, 4), round(128.0 / 240, 4)),
        CanvasPoint(round(149.5 / 320, 4), round(69.6 / 240, 4)),
    )
    assert action.points == expected
    resp = action.to_userresponse()
    assert resp['kind'] == 'drag'
    assert resp['start'] == list(expected[0])
    assert resp['end'] == list(expected[-1])
    assert len(resp['path']) == 5


SAMPLE_MAZE_QUESTION_PATH = (
    'AYEFwALwAQCCGQjy9vu+0+3S4/e3zeZQuZbo//bnozP/5qaDhQ8FAQDtBgj6EI4HoQfsDMMG1wOiB+sMCOwJ0hMjUOsGhwMkTwjqCbgTDUqvB7MBDkkI4AnwEghEtwdwB0M'
    'IwgmmEhw+6waMAxs9CI4J6hEyOMsFgAUxNwjmCNQRSjKXBJwGSTEIkAnyEZgT8grXA8QGlxPxCgj2G8wcTCDzAvQGSx8I6BvQHEQOvwGsB0MNCKAb1hxABVi8Bz8GCLYagB0'
    '4G6wD3AY3HAiGGqodNC38BNAFMy4I8BnQHTBDkAaoBC9ECIYatB2qB/sMxAbYA6kH/AwYuBGiBT/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYlgqOEj/'
    'wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEY8gneEj/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEY5AmoEz/wAa8BsAHvAUDvAT+vAa8'
    'BP+8BQO8BsAGvAfABP/ABQLABsAEY7AnsEz/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYiAqqFD/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/A'
    'BQLABsAEYugriFD/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYhAuUFT/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYnB6GID/wAa8B'
    'sAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEY6B6mID/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYrB+0ID/wAa8BsAHvAUDvAT+vAa8BP+8B'
    'QO8BsAGvAfABP/ABQLABsAEY7B+uID/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYpCCSID/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABs'
    'AEY2CDkHz/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYiCGgHz/wAa8BsAHvAUDvAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAEYsiikEj/wAa8BsAHvAUD'
    'vAT+vAa8BP+8BQO8BsAGvAfABP/ABQLABsAECAO0GCNYQ+gahB+wM+wWvA6IH6wwIyAnCEyNQowbnAiRPCMIJsBMNSt8GowEOSQi4CfQSCETnBmgHQwieCbYSHD6jBuwCGz0I'
    '8AiEEjI4jwXMBDE3CNAI9hFKMusD2AVJMQj+CJYSmBPyCrMD/AWXE/EKCOYb8BxMINMCrAZLHwjgG/gcRA6vAdwGQw0Iohv+HEAFVOwGPwYIyBqkHTgbiAOUBjccCKAayB00L'
    'cgElAUzLgiQGuYdMEPQBfwDL0QIqBrIHaoH+wyABrADqQf8DBiQEaIFOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARjuCY4SOdwBoQGiAdsBOtsBOaEBoQ'
    'E52wE62wGiAaEB3AE53AE6ogGiARjKCd4SOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARi8CagTOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE'
    '6ogGiARjECewTOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARjgCaoUOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARiSCuIUOdwBoQGiA'
    'dsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARjcCpQVOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARj0HYYgOdwBoQGiAdsBOtsBOaEBoQE52wE62w'
    'GiAaEB3AE53AE6ogGiARjAHqYgOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARiEH7QgOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARj'
    'EH64gOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARj8H5IgOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARiwIOQfOdwBoQGiAdsBOtsBO'
    'aEBoQE52wE62wGiAaEB3AE53AE6ogGiARjgIKAfOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3AE53AE6ogGiARiKKKQSOdwBoQGiAdsBOtsBOaEBoQE52wE62wGiAaEB3A'
    'E53AE6ogGiAQMAMzDAEKIFC14jVjlKSTpVJF0MXQtVI0k5OUkjVQtdDF0kVTpJSjlWI14LXgxWJEo6OkokVgQAMzCKKKQSDXIrakVcW0ZpLHEOcQ1pK1tFRVsraQ1xDnEsaUZb'
    'XEVqK3INcg5qLFxGRlwsagUAMzDWJqQSB0QZPik2NSo9GkMIQwc9GTUpKTUZPQdDCEMaPSo1Nik+GUQHRAg+GjYqKjYaPoQBAIZ3AdgNogWPA48DoAagBgIGADIwhAIAB0QZPik'
    '2NSo9GkMIQwc9GTUpKTUZPQdDCEMaPSo1Nik+GUQHRAg+GjYqKjYaPgcAMTAUTwEUBxQNEA8OEwgTAhMBEwcPDQ0PBxMBEwITCBMODxANFAcUARQCFAgQDg4QCBQ='
)


def test_solve_canvas_maze():
    sc = decode_scene(SAMPLE_MAZE_QUESTION_PATH)
    assert len(sc.below[1].points) == 31
    action = solve_canvas(sc)
    assert action == find_maze_path(sc)
    assert action.kind == 'drag'
    assert action.points[0] == CanvasPoint(round(87.6 / 320, 4), round(33.7 / 240, 4))
    assert action.points[-1] == CanvasPoint(
        round(234.5 / 320, 4), round(117.0 / 240, 4)
    )
    assert len(action.points) > 4
    corridor = sc.below[1]
    assert all(
        point_in_layer(pt.x * sc.w, pt.y * sc.h, corridor) for pt in action.points
    )


def test_gen_canvas_track_tap_and_drag():
    cup_action = solve_canvas(SAMPLE_QUESTION_PATH)
    payload, timed_tap = gen_canvas_track(cup_action, wait_ms=8400)
    assert payload['m'] == PointerType.MOUSE
    assert payload['p'][-1][3] == TrackType.END
    assert payload['e'] - payload['s'] < 2000
    assert timed_tap.passtime >= 8400
    assert timed_tap.kind == 'tap'
    assert timed_tap.points[0].t == timed_tap.passtime
    assert timed_tap.to_userresponse()['point'][2] == timed_tap.passtime

    maze_action = solve_canvas(SAMPLE_MAZE_QUESTION_PATH)
    drag_payload, timed_drag = gen_canvas_track(
        maze_action, pointer_type=PointerType.TOUCH
    )
    assert drag_payload['m'] == PointerType.TOUCH
    assert timed_drag.kind == 'drag'
    assert len(timed_drag.points) >= len(maze_action.points)
    assert timed_drag.points[0].t == 0
    assert timed_drag.points[-1].t == timed_drag.passtime
    assert timed_drag.points == tuple(sorted(timed_drag.points, key=lambda p: p.t))


def test_geetest_auto_solve_canvas():
    ans = Geetest.auto_solve(
        cast(
            CanvasPayload,
            {
                'captcha_type': 'canvas',
                'question_path': SAMPLE_QUESTION_PATH,
                'answer_path': {'version': 2, 'content': []},
            },
        )
    )
    assert ans['passtime'] >= round(202 / 24 * 1000)
    assert ans['userresponse'][0]['kind'] == 'tap'
    assert ans['userresponse'][0]['point'][2] == ans['passtime']
    assert ans['track']['p'][-1][3] == TrackType.END

    maze_ans = Geetest.auto_solve(
        cast(
            CanvasPayload,
            {
                'captcha_type': 'canvas',
                'question_path': SAMPLE_MAZE_QUESTION_PATH,
                'answer_path': {'version': 2, 'content': []},
            },
        ),
        pointer_type=PointerType.TOUCH,
    )
    assert maze_ans['userresponse'][0]['kind'] == 'drag'
    assert maze_ans['track']['m'] == PointerType.TOUCH
