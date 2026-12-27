"""方向类 Icon 验证码自动标注采集脚本。

利用现有方向模型 + 极验服务端 `/verify` 校验：
- 校验通过 (`result == 'success'`) 的样本写入 `<out>/images/`、`<out>/ques/` 与 `<out>/labels.json`；
- 开启 `--save-hard` 时，将旧模型漏检/错判或校验失败的难样本写入 `<out>/hard/`。

Usage:
  uv run python scripts/collect/icon_direction_label.py
  uv run python scripts/collect/icon_direction_label.py -n 200 -c 4 --save-hard
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any

from wulu_geetest_bypass_icon._common import UnsupportedQuestionError, decode_image
from wulu_geetest_bypass_icon._config import DIR_HASHES
from wulu_geetest_bypass_icon.solver import Detection, _detect, _match_direction

from wulu_geetest_bypass import Geetest
from wulu_geetest_bypass._exceptions import GeetestError, RateLimitError
from wulu_geetest_bypass.utils import detect_icon_type

CAPTCHA_ID = 'af29b3003fc94f2ba29e865b31ee86ee'
DEFAULT_COUNT = 50
DEFAULT_CONCURRENCY = 4
DEFAULT_OUT = (
    Path(__file__).resolve().parents[2]
    / 'resources'
    / 'collect'
    / 'icon_direction_labeled'
)


def _extract_annotations(
    bg_bytes: bytes,
    ques_blobs: list[bytes],
) -> tuple[int, int, list[dict[str, Any]], list[Detection]]:
    bg = decode_image(bg_bytes)
    if bg is None:
        raise ValueError('failed to decode background image')

    h, w = bg.shape[:2]
    detections = _detect(bg)
    used: set[int] = set()
    targets: list[dict[str, Any]] = []

    for order, q_bytes in enumerate(ques_blobs):
        q_md5 = hashlib.md5(q_bytes).hexdigest()
        direction = DIR_HASHES.get(q_md5)
        if direction is None:
            raise UnsupportedQuestionError(f'unknown question md5: {q_md5}')
        before = set(used)
        center = _match_direction(direction, detections, used, h, w)
        if center is None:
            raise UnsupportedQuestionError(f'missing detection for {direction}')
        det = detections[next(iter(used - before))]
        targets.append(
            {
                'order': order,
                'direction': direction,
                'ques_md5': q_md5,
                'bbox': det['bbox'],
                'center': [round(center[0], 6), round(center[1], 6)],
                'conf': round(det['conf'], 4),
            }
        )

    return w, h, targets, detections


def _detect_raw(bg_bytes: bytes) -> tuple[int, int, list[Detection]]:
    bg = decode_image(bg_bytes)
    if bg is None:
        raise ValueError('failed to decode background image')
    h, w = bg.shape[:2]
    return w, h, _detect(bg)


def _save_ques(
    ques_dir: Path, ques_names: list[str], ques_blobs: list[bytes]
) -> list[str]:
    saved_paths: list[str] = []
    for name, blob in zip(ques_names, ques_blobs, strict=True):
        path = ques_dir / name
        if not path.exists():
            path.write_bytes(blob)
        saved_paths.append(f'ques/{name}')
    return saved_paths


def _load_existing(labels_path: Path) -> list[dict[str, Any]]:
    if not labels_path.exists():
        return []
    data = json.loads(labels_path.read_text(encoding='utf-8'))
    return list(data) if isinstance(data, list) else []


def _save_json(path: Path, records: list[dict[str, Any]]) -> None:
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


async def collect_labeled(
    *,
    count: int,
    out_dir: Path,
    concurrency: int,
    captcha_id: str,
    delay: float,
    proxy: str | None,
    save_hard: bool,
) -> None:
    images_dir = out_dir / 'images'
    ques_dir = out_dir / 'ques'
    images_dir.mkdir(parents=True, exist_ok=True)
    ques_dir.mkdir(parents=True, exist_ok=True)
    labels_path = out_dir / 'labels.json'

    hard_dir = out_dir / 'hard'
    hard_images_dir = hard_dir / 'images'
    hard_labels_path = hard_dir / 'hard.json'
    if save_hard:
        hard_images_dir.mkdir(parents=True, exist_ok=True)

    records = _load_existing(labels_path)
    seen = {Path(r['image']).name for r in records if 'image' in r}

    hard_records = _load_existing(hard_labels_path) if save_hard else []
    seen_hard = {Path(r['image']).name for r in hard_records if 'image' in r}

    client_options = {'proxy': proxy} if proxy else {}
    g = Geetest(
        captcha_id=captcha_id,
        risk_type='icon',
        client_options=client_options,  # type: ignore[arg-type]
    )

    lock = asyncio.Lock()
    stats = {'saved': 0, 'hard': 0, 'attempts': 0, 'skipped': 0, 'failed': 0}

    def _record_hard_unlocked(
        img_name: str,
        bg_bytes: bytes,
        ques_names: list[str],
        ques_blobs: list[bytes],
        reason: str,
    ) -> None:
        if not save_hard or img_name in seen_hard:
            return
        w, h, detections = _detect_raw(bg_bytes)
        (hard_images_dir / img_name).write_bytes(bg_bytes)
        ques_rel = _save_ques(ques_dir, ques_names, ques_blobs)
        expected = [
            {
                'order': i,
                'ques_md5': (md5 := hashlib.md5(q).hexdigest()),
                'direction': DIR_HASHES.get(md5),
            }
            for i, q in enumerate(ques_blobs)
        ]
        hard_records.append(
            {
                'image': f'hard/images/{img_name}',
                'ques': ques_rel,
                'width': w,
                'height': h,
                'reason': reason,
                'expected': expected,
                'detections': [
                    {
                        'direction': d['direction'],
                        'bbox': d['bbox'],
                        'conf': round(d['conf'], 4),
                    }
                    for d in detections
                ],
            }
        )
        seen_hard.add(img_name)
        _save_json(hard_labels_path, hard_records)
        stats['hard'] += 1

    async def worker() -> None:
        while True:
            async with lock:
                if stats['saved'] >= count:
                    return
                stats['attempts'] += 1
                attempt_id = stats['attempts']

            img_name: str | None = None
            ques_names: list[str] = []
            data: dict[str, Any] = {}
            try:
                data = dict(await g.load())
                if data.get('captcha_type') != 'icon':
                    async with lock:
                        stats['skipped'] += 1
                    continue
                ques_paths = list(data.get('ques') or [])
                if detect_icon_type(ques_paths) != 'direction':
                    async with lock:
                        stats['skipped'] += 1
                    continue

                img_name = Path(str(data['imgs'])).name
                ques_names = [Path(str(p)).name for p in ques_paths]
                resp = await g.verify(data)  # type: ignore[arg-type]

                bg_bytes = data['imgs']
                ques_blobs = data['ques']
                if not isinstance(bg_bytes, bytes) or not all(
                    isinstance(q, bytes) for q in ques_blobs
                ):
                    continue

                result = resp['data']['result']
                if result != 'success':
                    async with lock:
                        stats['failed'] += 1
                        _record_hard_unlocked(
                            img_name,
                            bg_bytes,
                            ques_names,
                            ques_blobs,
                            f'verify={result}',
                        )
                    print(f'[#{attempt_id}] verify={result}')
                    continue

                width, height, targets, detections = _extract_annotations(
                    bg_bytes, ques_blobs
                )

                async with lock:
                    if stats['saved'] >= count:
                        return
                    if img_name in seen:
                        stats['skipped'] += 1
                        continue
                    (images_dir / img_name).write_bytes(bg_bytes)
                    ques_rel = _save_ques(ques_dir, ques_names, ques_blobs)
                    records.append(
                        {
                            'image': f'images/{img_name}',
                            'ques': ques_rel,
                            'width': width,
                            'height': height,
                            'targets': targets,
                            'detections': [
                                {
                                    'direction': d['direction'],
                                    'bbox': d['bbox'],
                                    'conf': round(d['conf'], 4),
                                }
                                for d in detections
                            ],
                        }
                    )
                    seen.add(img_name)
                    _save_json(labels_path, records)
                    stats['saved'] += 1
                    print(
                        f'[{stats["saved"]}/{count}] saved {img_name} ({len(targets)} targets)'
                    )
            except RateLimitError as e:
                async with lock:
                    stats['failed'] += 1
                print(f'[#{attempt_id}] rate limited: {e}')
                await asyncio.sleep(3.0)
            except UnsupportedQuestionError as e:
                async with lock:
                    stats['failed'] += 1
                    bg_bytes = data.get('imgs')
                    ques_blobs = data.get('ques')
                if (
                    img_name
                    and ques_names
                    and isinstance(bg_bytes, bytes)
                    and isinstance(ques_blobs, list)
                    and all(isinstance(q, bytes) for q in ques_blobs)
                ):
                    _record_hard_unlocked(
                        img_name, bg_bytes, ques_names, ques_blobs, str(e)
                    )
                print(f'[#{attempt_id}] hard: {e}')
            except (GeetestError, ValueError, RuntimeError) as e:
                async with lock:
                    stats['failed'] += 1
                print(f'[#{attempt_id}] skipped: {e}')

            if delay > 0:
                await asyncio.sleep(delay)

    await asyncio.gather(*(worker() for _ in range(max(1, min(concurrency, count)))))
    print(
        f'done: saved={stats["saved"]}, hard={stats["hard"]}, attempts={stats["attempts"]}, '
        f'failed={stats["failed"]}, skipped={stats["skipped"]} -> {labels_path}'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description='方向类 Icon 验证码自动标注采集')
    parser.add_argument(
        '-n',
        '--count',
        type=int,
        default=DEFAULT_COUNT,
        help=f'目标采集数 (默认 {DEFAULT_COUNT})',
    )
    parser.add_argument(
        '-c',
        '--concurrency',
        type=int,
        default=DEFAULT_CONCURRENCY,
        help=f'并发数 (默认 {DEFAULT_CONCURRENCY})',
    )
    parser.add_argument(
        '-o',
        '--out',
        type=Path,
        default=DEFAULT_OUT,
        help='输出目录 (含 images/、ques/ 与 labels.json)',
    )
    parser.add_argument('--captcha-id', default=CAPTCHA_ID, help='captcha_id')
    parser.add_argument('--delay', type=float, default=0.0, help='每次请求间隔秒数')
    parser.add_argument('--proxy', default=None, help='可选代理 URL')
    parser.add_argument(
        '--save-hard',
        action='store_true',
        help='同时将旧模型漏检/错判或校验失败的难样本保存到 hard/',
    )
    args = parser.parse_args()

    asyncio.run(
        collect_labeled(
            count=args.count,
            out_dir=args.out,
            concurrency=args.concurrency,
            captcha_id=args.captcha_id,
            delay=args.delay,
            proxy=args.proxy,
            save_hard=args.save_hard,
        )
    )


if __name__ == '__main__':
    main()
