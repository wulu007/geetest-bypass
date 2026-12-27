from __future__ import annotations

import os
from pathlib import Path

import pooch
from platformdirs import user_cache_dir

# ==================== 1. 统一的基础配置 ====================
DEFAULT_ENDPOINT = 'https://huggingface.co'
DEFAULT_BASE_CACHE = user_cache_dir('wulu-geetest-bypass', appauthor=False)
BASE_CACHE = Path(os.environ.get('WULU_CACHE_DIR', DEFAULT_BASE_CACHE))
ROOT = Path(__file__).resolve().parents[4]

# ==================== 2. 模型资产规范声明 ====================
MODEL_PATH = 'yolo-icon/20260825/direction.onnx'
LOCATE_REL_PATH = 'yolo-icon/20260825/locate.onnx'
SIAMESE_REL_PATH = 'yolo-icon/20260825/siamese.onnx'


# ==================== 3. 核心加载逻辑 ====================
def _get_downloader(progressbar: bool = True) -> pooch.HTTPDownloader:
    token = os.environ.get('HF_TOKEN')
    headers = {'Authorization': f'Bearer {token.strip()}'} if token else {}
    return pooch.HTTPDownloader(progressbar=progressbar, headers=headers)


def get_fetcher() -> pooch.Pooch:
    endpoint = os.environ.get('HF_ENDPOINT', DEFAULT_ENDPOINT).rstrip('/')
    return pooch.create(
        path=BASE_CACHE,
        base_url='',
        registry={
            MODEL_PATH: 'SHA256:b536dad9b59a45765c09b45a4cac6160a503d69d895edaf50b32bfb11b974cd2',
            LOCATE_REL_PATH: 'SHA256:506a890eaef6fc3a0d99f2f2521c9303ef992cc0bb47d8fd06139eb0368e76ee',
            SIAMESE_REL_PATH: 'SHA256:684e04f60777a83636295b1a08b47e2443d97cda0e46e171ce39e50e5df1875c',
        },
        urls={
            MODEL_PATH: f'{endpoint}/wulu007/gt/resolve/main/{MODEL_PATH}',
            LOCATE_REL_PATH: f'{endpoint}/wulu007/gt/resolve/main/{LOCATE_REL_PATH}',
            SIAMESE_REL_PATH: f'{endpoint}/wulu007/gt/resolve/main/{SIAMESE_REL_PATH}',
        },
    )


def _resolve_asset(rel_path: str, *env_vars: str) -> Path:
    # 1. 环境变量优先
    for env_var in env_vars:
        env_p = os.environ.get(env_var)
        if env_p and Path(env_p).is_file():
            return Path(env_p)

    # 2. 本地开发仓库路径
    local_dev_file = ROOT / 'repo' / 'gt' / rel_path
    if local_dev_file.is_file():
        return local_dev_file

    # 3. Pooch >> BASE_CACHE / rel_path
    fetcher = get_fetcher()
    # pyrefly: ignore[bad-argument-type]
    return Path(fetcher.fetch(rel_path, downloader=_get_downloader(progressbar=True)))


def get_model_path() -> Path:
    return _resolve_asset(MODEL_PATH, 'WULU_ICON_MODEL_PATH', 'WULU_ICON_MODEL')


def get_locate_model_path() -> Path:
    return _resolve_asset(LOCATE_REL_PATH, 'WULU_ICON_LOCATE_PATH')


def get_siamese_model_path() -> Path:
    return _resolve_asset(SIAMESE_REL_PATH, 'WULU_ICON_SIAMESE_PATH')


if __name__ == '__main__':
    print(f'DIR:     {get_model_path()}')
    print(f'LOCATE:  {get_locate_model_path()}')
    print(f'SIAMESE: {get_siamese_model_path()}')
