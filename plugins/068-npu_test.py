#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Load an NPU model and run one inference (read-only).

RDK X5 uses hobot_dnn/hbm_runtime (.bin), RK3588 uses rknnlite (.rknn),
A733 uses the Allwinner VIPLite vpm_run demo (.nb) and Jetson Orin NX uses
TensorRT through trtexec (.engine). The test never enables motors and never
writes to the board.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from loader.board_context import board_id
from loader.plugin_helpers import plugin_params, result


PLUGIN = {
    'id': 'RP068',
    'station': ['robopi2', 'rdkx5', 'opi5pro', 'jetson', 'robopi5'],
    'clients': ['tui', 'csharp'],
    'author': 'wentywenty',
    'name': 'NPU model load and single-frame inference',
    'version': '1.2',
    'lifecycle': 'testing',
    'kind': 'test',
    'generic': False,
    'safety': 'query',
    'category': 'ai',
    'component': ['inference'],
    'requires': ['npu'],
    'depends_on': [],
    'timeout_s': 30,
    'inputs': [
        {'name': 'model', 'label': '模型/engine 路径（留空自动查找）',
         'type': 'text', 'required': False},
        {'name': 'iterations', 'label': '推理次数', 'type': 'integer',
         'default': 1, 'minimum': 1, 'maximum': 10},
        {'name': 'shape', 'label': 'RK 输入 shape（逗号分隔）', 'type': 'text',
         'default': '1,3,224,224'},
        {'name': 'dtype', 'label': 'RK 输入类型', 'type': 'choice',
         'choices': ['uint8', 'float32'], 'default': 'uint8'},
    ],
    'documentation': {
        'title': 'NPU 模型加载与单帧推理',
        'criterion': 'RDK X5 用 hobot_dnn/hbm_runtime 加载 .bin 并推理；'
                     'RK3588 用 rknnlite 加载 .rknn 并推理；A733 用 VIPLite vpm_run 跑 .nb；'
                     'Orin NX 用 trtexec 加载 .engine。'
                     '加载或推理失败为 fail，找不到模型为 skip，运行时缺少推理 API 为 needs_review。',
    },
}

SEARCH_DIRS = {
    'rdkx5': ('/opt/hobot/model', '/usr/share/hobot/model', str(Path.home() / 'models')),
    'robopi2': ('/opt/rockchip/models', '/usr/share/rknn', '/usr/share/rockchip',
                str(Path.home() / 'models')),
    'opi5pro': ('/opt/rockchip/models', '/usr/share/rknn', '/usr/share/rockchip',
                str(Path.home() / 'models')),
    'robopi5': ('/opt/vpm_run', '/opt/npu', '/opt/yolov5', str(Path.home() / 'models')),
    'jetson': ('/opt/tensorrt', '/usr/src/tensorrt', str(Path.home() / 'models')),
}
MODEL_PATTERNS = {
    'rdkx5': ('*.bin',),
    'robopi2': ('*.rknn',),
    'opi5pro': ('*.rknn',),
    'robopi5': ('*.nb',),
    'jetson': ('*.engine', '*.plan', '*.trt'),
}
RK_BOARDS = ('robopi2', 'opi5pro')


def params():
    if '--params' in sys.argv or '--params-stdin' in sys.argv:
        return plugin_params()
    return {}


def find_model(board, explicit):
    if explicit:
        path = Path(explicit)
        return path if path.is_file() else None
    for root in SEARCH_DIRS.get(board, ()):
        for pattern in MODEL_PATTERNS.get(board, ()):
            hits = sorted(Path(root).rglob(pattern))
            if hits:
                return hits[0]
    return None


def rdkx5(model, iterations):
    try:
        from hobot_dnn import pyeasy_dnn as dnn
    except ImportError:
        dnn = None
    if dnn is not None:
        try:
            models = dnn.load(str(model))
        except Exception as exc:  # noqa: BLE001 - report loader failure
            return result('fail', f'BPU model load failed: {exc}',
                          details={'model': str(model), 'runtime': 'hobot_dnn'})
        if not models:
            return result('fail', 'BPU runtime returned no model',
                          details={'model': str(model)})
        net = models[0]
        try:
            import numpy as np
            properties = net.inputs[0].properties
            shape = getattr(properties, 'shape', None)
            if shape is None:
                return result('needs_review', 'model loaded; input shape unknown',
                              details={'model': str(model)})
            tensor = np.zeros(shape, dtype=getattr(properties, 'dtype', None) or np.float32)
            for _ in range(iterations):
                net.forward(tensor)
        except ImportError as exc:
            return result('needs_review', f'model loaded; numpy missing: {exc}',
                          details={'model': str(model)})
        except Exception as exc:  # noqa: BLE001 - inference failure
            return result('fail', f'BPU inference failed: {exc}',
                          details={'model': str(model)})
        return result('pass', f'loaded and ran {iterations} inference(s)',
                      value=iterations, unit='runs',
                      details={'model': str(model), 'runtime': 'hobot_dnn'})
    try:
        import hbm_runtime
    except ImportError as exc:
        return result('skip', f'no BPU runtime available: {exc}')
    try:
        runtime = hbm_runtime.HB_HBMRuntime(str(model))
    except Exception as exc:  # noqa: BLE001 - report loader failure
        return result('fail', f'BPU model load failed: {exc}',
                      details={'model': str(model), 'runtime': 'hbm_runtime'})
    return result('needs_review', 'model loaded; runtime has no inference API',
                  details={'model': str(model), 'runtime': 'hbm_runtime',
                           'model_names': getattr(runtime, 'model_names', None)})


def rk3588(model, iterations, shape, dtype):
    try:
        from rknnlite.api import RKNNLite
    except ImportError:
        return result('skip', 'rknnlite is not installed')
    try:
        import numpy as np
    except ImportError as exc:
        return result('needs_review', f'rknnlite present but numpy missing: {exc}')
    rknn = RKNNLite()
    try:
        if rknn.load_rknn(str(model)) != 0:
            return result('fail', 'RKNN model load failed',
                          details={'model': str(model), 'runtime': 'rknnlite'})
        if rknn.init_runtime() != 0:
            return result('fail', 'RKNN runtime init failed',
                          details={'model': str(model)})
        try:
            dims = tuple(int(part) for part in shape.split(','))
            array = np.zeros(dims, dtype=getattr(np, dtype))
        except (TypeError, ValueError):
            return result('fail', f'invalid input shape: {shape}')
        for _ in range(iterations):
            outputs = rknn.inference(inputs=[array])
        if not outputs:
            return result('fail', 'RKNN inference returned no outputs',
                          details={'model': str(model)})
        return result('pass', f'loaded and ran {iterations} inference(s)',
                      value=iterations, unit='runs',
                      details={'model': str(model), 'runtime': 'rknnlite',
                               'input_shape': list(dims), 'dtype': dtype})
    except Exception as exc:  # noqa: BLE001 - report runtime failure
        return result('fail', f'RKNN inference failed: {exc}',
                      details={'model': str(model)})
    finally:
        try:
            rknn.release()
        except Exception:  # noqa: BLE001 - best effort
            pass


def allwinner(model, iterations):
    demo = Path('/opt/vpm_run/vpm_run')
    environment = dict(os.environ)
    environment.setdefault('LD_LIBRARY_PATH', '/usr/lib/sun60iw2-npu')
    if demo.is_file():
        sample_dir = Path('/opt/vpm_run')
        sample = sample_dir / 'sample.txt'
        if model:
            input_file = sample_dir / 'input_0.dat'
            if not input_file.is_file():
                return result('needs_review',
                              'model given but /opt/vpm_run/input_0.dat is missing',
                              details={'model': str(model)})
            import tempfile
            sample = Path(tempfile.mkdtemp(prefix='npu-')) / 'sample.txt'
            sample.write_text(f'[network]\n{Path(model).resolve()}\n[input]\n{input_file}\n',
                              encoding='utf-8')
        tail = []
        for _ in range(iterations):
            process = run([str(demo), str(sample)], timeout=25, cwd=str(demo.parent),
                          env=environment)
            if process is None or process.returncode:
                output = '' if process is None else (process.stdout or '') + (process.stderr or '')
                tail = [line for line in output.splitlines() if line.strip()][-6:]
                return result('fail', 'VIPLite vpm_run failed',
                              details={'model': str(model), 'output': tail})
            tail = [line for line in ((process.stdout or '') + (process.stderr or '')).splitlines()
                    if line.strip()][-6:]
        return result('pass', f'VIPLite ran {iterations} inference(s)', value=iterations,
                      unit='runs', details={'runtime': 'viplite', 'model': str(model),
                                            'output': tail})
    yolov5 = Path('/opt/yolov5/yolov5')
    if yolov5.is_file():
        process = run([str(yolov5)], timeout=25, cwd=str(yolov5.parent), env=environment)
        if process is not None and process.returncode == 0:
            return result('pass', 'VIPLite yolov5 demo ran', value=1, unit='runs',
                          details={'runtime': 'viplite', 'demo': str(yolov5)})
        return result('fail', 'VIPLite yolov5 demo failed', details={'demo': str(yolov5)})
    return result('skip', 'VIPLite runtime/demo not installed')


def orin(model, iterations):
    exe = shutil.which('trtexec') or '/usr/src/tensorrt/bin/trtexec'
    if not Path(exe).is_file():
        return result('skip', 'trtexec is not installed')
    command = [exe, f'--loadEngine={model}', f'--iterations={iterations}',
               '--warmUp=0', '--duration=0', f'--avgRuns={iterations}']
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=25,
                                 check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return result('error', f'trtexec failed: {exc}', details={'model': str(model)})
    output = (process.stdout or '') + (process.stderr or '')
    ok = process.returncode == 0 and 'PASS' in output.upper()
    tail = [line for line in output.splitlines() if line.strip()][-6:]
    return result('pass' if ok else 'fail',
                  'TensorRT engine loaded and ran' if ok else 'TensorRT engine load/inference failed',
                  value=iterations if ok else None, unit='runs' if ok else None,
                  details={'model': str(model), 'runtime': 'tensorrt',
                           'returncode': process.returncode, 'output': tail})


def probe(board=None, model='', iterations=1, shape='1,3,224,224', dtype='uint8'):
    board = board or board_id()[0]
    if board not in SEARCH_DIRS:
        return result('skip', f'no NPU test for board {board or "unknown"}')
    path = find_model(board, model)
    if path is None:
        return result('skip', 'no model found; pass model=<abs path> or install one',
                      details={'board': board})
    if board == 'rdkx5':
        return rdkx5(path, iterations)
    if board in RK_BOARDS:
        return rk3588(path, iterations, shape, dtype)
    if board == 'robopi5':
        return allwinner(model or path, iterations)
    return orin(path, iterations)


if __name__ == '__main__':
    print(json.dumps(probe(**params()), ensure_ascii=False))
