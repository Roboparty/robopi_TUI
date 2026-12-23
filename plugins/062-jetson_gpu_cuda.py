#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0
# Copyright (C) 2026 wentywenty

"""Check Jetson GPU device node, CUDA runtime allocation, kernel execution, and TensorRT tools."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time

from loader.plugin_helpers import result


PLUGIN = {
    'id': 'RP062',
    'station': ['jetson'],
    'clients': ['tui', 'csharp'],
    'author': 'MsFANRUI',
    'name': 'Jetson GPU compute (CUDA vector addition)',
    'version': '1.3',
    'lifecycle': 'testing',
    'safety': 'passive',
    'category': 'ai',
    'component': ['inference'],
    'requires': ['jetson'],
    'timeout_s': 30,
    'documentation': {
        'title': 'Jetson GPU 计算校验（CUDA 向量加法）',
        'criterion': '确认 `/dev/nvhost-gpu` 存在、CUDA 可枚举设备并完成 16M float 向量加法的真实 GPU Kernel 计算校验（H2D -> vec_add -> D2H），同时记录 nvcc、trtexec 与 nvidia_drm 状态。',
    },
}

CUDA_DEV_ATTR_COMPUTE_CAPABILITY_MAJOR = 75
CUDA_DEV_ATTR_COMPUTE_CAPABILITY_MINOR = 76
KERNEL_CACHE_DIR = Path('/var/cache/robopi-tui/gpu')

VEC_ADD_CU = r"""
#include <stdio.h>
#include <stdlib.h>
#include <cuda_runtime.h>

#define CHECK(call) do { \
    cudaError_t err = (call); \
    if (err != cudaSuccess) { \
        fprintf(stderr, "CUDA error at line %d: %s (%d)\n", __LINE__, cudaGetErrorString(err), err); \
        return 1; \
    } \
} while (0)

__global__ void vec_add(const float *a, const float *b, float *c, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) c[i] = a[i] + b[i];
}

int main() {
    int drv = 0, rt = 0;
    cudaDriverGetVersion(&drv);
    cudaRuntimeGetVersion(&rt);

    const int N = 16 * 1024 * 1024;
    size_t bytes = (size_t)N * sizeof(float);
    float *h_a = (float*)malloc(bytes);
    float *h_b = (float*)malloc(bytes);
    float *h_c = (float*)malloc(bytes);
    if (!h_a || !h_b || !h_c) {
        fprintf(stderr, "Host malloc failed\n");
        return 2;
    }
    for (int i = 0; i < N; i++) {
        h_a[i] = 1.0f;
        h_b[i] = 2.0f;
    }

    float *d_a = NULL, *d_b = NULL, *d_c = NULL;
    CHECK(cudaMalloc(&d_a, bytes));
    CHECK(cudaMalloc(&d_b, bytes));
    CHECK(cudaMalloc(&d_c, bytes));
    CHECK(cudaMemcpy(d_a, h_a, bytes, cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(d_b, h_b, bytes, cudaMemcpyHostToDevice));

    cudaEvent_t ev_start, ev_stop;
    CHECK(cudaEventCreate(&ev_start));
    CHECK(cudaEventCreate(&ev_stop));
    CHECK(cudaEventRecord(ev_start));
    vec_add<<<(N + 255) / 256, 256>>>(d_a, d_b, d_c, N);
    CHECK(cudaGetLastError());
    CHECK(cudaEventRecord(ev_stop));
    CHECK(cudaEventSynchronize(ev_stop));
    float kernel_ms = 0.0f;
    CHECK(cudaEventElapsedTime(&kernel_ms, ev_start, ev_stop));

    CHECK(cudaMemcpy(h_c, d_c, bytes, cudaMemcpyDeviceToHost));

    int ok = 1;
    for (int i = 0; i < N; i += 4093) {
        if (h_c[i] != 3.0f) { ok = 0; break; }
    }
    if (h_c[0] != 3.0f || h_c[N - 1] != 3.0f) ok = 0;

    printf("{\"driver_cuda\":%d,\"runtime_cuda\":%d,\"elements\":%d,\"kernel_ms\":%.3f,\"pass\":%s}\n",
           drv, rt, N, kernel_ms, ok ? "true" : "false");

    cudaEventDestroy(ev_start);
    cudaEventDestroy(ev_stop);
    cudaFree(d_a);
    cudaFree(d_b);
    cudaFree(d_c);
    free(h_a);
    free(h_b);
    free(h_c);
    return ok ? 0 : 1;
}
""".lstrip()


def _check_cuda():
    candidates = [
        'libcudart.so',
        '/usr/local/cuda/lib64/libcudart.so',
        '/usr/local/cuda/targets/aarch64-linux/lib/libcudart.so',
    ]
    lib = None
    lib_path = ''
    for candidate in candidates:
        try:
            lib = ctypes.CDLL(candidate)
            lib_path = candidate
            break
        except OSError:
            continue
    if lib is None:
        return {'available': False, 'error': 'libcudart.so not found'}
    count = ctypes.c_int(0)
    rc = lib.cudaGetDeviceCount(ctypes.byref(count))
    if rc != 0:
        return {'available': False, 'library': lib_path, 'error': f'cudaGetDeviceCount failed (code {rc})'}

    arch = ''
    if count.value >= 1:
        maj, minor = ctypes.c_int(0), ctypes.c_int(0)
        if (lib.cudaDeviceGetAttribute(ctypes.byref(maj), CUDA_DEV_ATTR_COMPUTE_CAPABILITY_MAJOR, 0) == 0
                and lib.cudaDeviceGetAttribute(ctypes.byref(minor), CUDA_DEV_ATTR_COMPUTE_CAPABILITY_MINOR, 0) == 0):
            arch = f'sm_{maj.value}{minor.value}'

    ptr = ctypes.c_void_p()
    alloc_rc = lib.cudaMalloc(ctypes.byref(ptr), ctypes.c_size_t(1024 * 1024))
    if alloc_rc == 0 and ptr.value:
        lib.cudaFree(ptr)
    return {
        'available': True,
        'library': lib_path,
        'device_count': count.value,
        'arch': arch or 'sm_87',
        'malloc_1mb_ok': alloc_rc == 0,
    }


def _secure_cache_dir(cache_dir):
    if not cache_dir:
        return None
    path = Path(cache_dir)
    if os.name != 'posix':
        try:
            path.mkdir(parents=True, exist_ok=True)
            return path
        except OSError:
            return None
    euid = os.geteuid()
    try:
        if path.is_symlink():
            return None
        if not path.exists():
            parent = path.parent
            if not parent.exists():
                parent.mkdir(mode=0o755, parents=True, exist_ok=True)
            parent_st = parent.lstat()
            if stat.S_ISLNK(parent_st.st_mode) or not stat.S_ISDIR(parent_st.st_mode):
                return None
            if parent_st.st_mode & 0o022:
                if parent_st.st_uid == euid:
                    os.chmod(parent, (parent_st.st_mode & 0o777) & ~0o022)
                elif not (parent_st.st_mode & stat.S_ISVTX):
                    return None
            path.mkdir(mode=0o700, exist_ok=True)
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
            return None
        if st.st_uid != euid or (st.st_mode & 0o077):
            return None
        return path
    except OSError:
        return None


def _is_secure_binary(path):
    try:
        st = path.lstat()
    except OSError:
        return False
    if not stat.S_ISREG(st.st_mode):
        return False
    if os.name == 'posix' and (st.st_uid != os.geteuid() or (st.st_mode & 0o077)):
        return False
    return True


def _run_cuda_kernel_test(nvcc_bin, arch='sm_87', cache_dir=KERNEL_CACHE_DIR):
    if not nvcc_bin:
        return {'ran': False, 'passed': False, 'error': 'nvcc not installed'}
    digest = hashlib.sha256(f'{arch}:{VEC_ADD_CU}'.encode('utf-8')).hexdigest()[:12]
    safe_dir = _secure_cache_dir(cache_dir)
    bin_path = safe_dir / f'robopi_gpu_vec_add_{arch}_{digest}' if safe_dir is not None else None
    compiled = False
    compile_ms = 0

    if bin_path is None or not _is_secure_binary(bin_path):
        t0 = time.monotonic()
        with tempfile.TemporaryDirectory(prefix='robopi_cuda_') as tmpdir:
            src_path = Path(tmpdir) / 'vec_add.cu'
            tmp_bin = Path(tmpdir) / 'vec_add'
            src_path.write_text(VEC_ADD_CU, encoding='utf-8')
            try:
                comp = subprocess.run(
                    [nvcc_bin, f'-arch={arch}', str(src_path), '-o', str(tmp_bin)],
                    capture_output=True, text=True, timeout=20, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                return {'ran': False, 'passed': False, 'arch': arch, 'error': f'nvcc failed: {exc}'}
            compile_ms = int((time.monotonic() - t0) * 1000)
            if comp.returncode != 0:
                err = (comp.stderr or comp.stdout).strip().splitlines()
                return {
                    'ran': False, 'passed': False, 'arch': arch, 'compile_ms': compile_ms,
                    'error': err[-1] if err else f'nvcc exited {comp.returncode}',
                }
            if os.name == 'posix':
                os.chmod(tmp_bin, 0o700)
            if bin_path is None:
                return _exec_kernel_binary(tmp_bin, arch, compiled=True, compile_ms=compile_ms)
            stage_path = None
            try:
                fd, stage_name = tempfile.mkstemp(prefix='.vec_add_', dir=str(safe_dir))
                os.close(fd)
                stage_path = Path(stage_name)
                shutil.copyfile(tmp_bin, stage_path)
                if os.name == 'posix':
                    os.chmod(stage_path, 0o700)
                os.replace(stage_path, bin_path)
            except OSError:
                if stage_path is not None:
                    try:
                        stage_path.unlink()
                    except OSError:
                        pass
                return _exec_kernel_binary(tmp_bin, arch, compiled=True, compile_ms=compile_ms)
        compiled = True

    return _exec_kernel_binary(bin_path, arch, compiled=compiled, compile_ms=compile_ms)


def _exec_kernel_binary(bin_path, arch, compiled, compile_ms):
    t0 = time.monotonic()
    try:
        run = subprocess.run([str(bin_path)], capture_output=True, text=True, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'ran': True, 'passed': False, 'arch': arch, 'error': f'kernel exec failed: {exc}'}
    total_ms = int((time.monotonic() - t0) * 1000)
    info = {
        'ran': True,
        'passed': False,
        'arch': arch,
        'compiled': compiled,
        'compile_ms': compile_ms,
        'total_ms': total_ms,
    }
    if run.returncode != 0:
        err = (run.stderr or run.stdout).strip().splitlines()
        info['error'] = err[-1] if err else f'exit code {run.returncode}'
        return info
    try:
        payload = json.loads(run.stdout.strip().splitlines()[-1])
        info.update(payload)
        info['passed'] = bool(payload.get('pass'))
    except (ValueError, IndexError):
        info['error'] = f'unexpected output: {run.stdout.strip()[:120]}'
    return info


def _cmd_line(cmd):
    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False)
        if completed.returncode == 0:
            lines = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
            return lines[-1] if lines else 'ok'
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ''


def _module_loaded(name):
    try:
        text = Path('/proc/modules').read_text(encoding='utf-8', errors='replace')
        return any(line.split()[0] == name for line in text.splitlines() if line.strip())
    except OSError:
        return False


def probe():
    gpu_node = Path('/dev/nvhost-gpu').exists()
    cuda = _check_cuda()
    nvcc_bin = shutil.which('nvcc') or ('/usr/local/cuda/bin/nvcc'
                                        if Path('/usr/local/cuda/bin/nvcc').is_file() else '')
    trtexec_bin = shutil.which('trtexec') or ('/usr/src/tensorrt/bin/trtexec'
                                              if Path('/usr/src/tensorrt/bin/trtexec').is_file() else '')
    nvcc_ver = _cmd_line([nvcc_bin, '--version']) if nvcc_bin else ''
    smi_info = _cmd_line(['nvidia-smi', '--query-gpu=name,driver_version',
                          '--format=csv,noheader']) if shutil.which('nvidia-smi') else ''
    nvidia_drm = _module_loaded('nvidia_drm')

    kernel_test = None
    if gpu_node and cuda.get('available') and cuda.get('device_count', 0) >= 1 and cuda.get('malloc_1mb_ok'):
        kernel_test = _run_cuda_kernel_test(nvcc_bin, arch=cuda.get('arch', 'sm_87'))

    details = {
        'nvhost_gpu': gpu_node,
        'nvidia_smi': smi_info or '(unavailable)',
        'nvidia_drm_loaded': nvidia_drm,
        'nvcc': nvcc_ver or '(not installed)',
        'trtexec': trtexec_bin or '(not installed)',
        'cuda': cuda,
        'kernel_test': kernel_test,
    }

    if not gpu_node:
        return result('fail', '/dev/nvhost-gpu not found', value=0, unit='gpus', details=details)
    if not cuda.get('available'):
        return result('needs_review',
                      f"/dev/nvhost-gpu present but CUDA check failed: {cuda.get('error', 'unknown')}",
                      value=0, unit='gpus', details=details)
    if cuda.get('device_count', 0) < 1 or not cuda.get('malloc_1mb_ok'):
        return result('fail', 'CUDA device count is 0 or memory allocation failed',
                      value=cuda.get('device_count', 0), unit='gpus', details=details)
    if kernel_test and not kernel_test.get('ran') and not nvcc_bin:
        return result('needs_review',
                      f"CUDA alloc OK ({cuda['device_count']} GPU, {cuda.get('arch', '')}) but nvcc not installed for kernel test",
                      value=cuda['device_count'], unit='gpus', details=details)
    if not kernel_test or not kernel_test.get('passed'):
        err = (kernel_test or {}).get('error', 'unknown error')
        return result('fail', f"CUDA vec_add kernel test failed: {err}",
                      value=cuda['device_count'], unit='gpus', details=details)

    kernel_ms = kernel_test.get('kernel_ms')
    timing = f', kernel {kernel_ms:.1f}ms' if isinstance(kernel_ms, (int, float)) else ''
    msg = f"GPU ready ({cuda['device_count']} CUDA device, {cuda.get('arch', '')}, 16M vec_add PASS{timing})"
    if smi_info:
        msg += f' [{smi_info}]'
    return result('pass', msg, value=cuda['device_count'], unit='gpus', details=details)


if __name__ == '__main__':
    print(json.dumps(probe(), ensure_ascii=False))
