"""Best-effort release of GPU allocator memory between heavy ML runs (PyTorch / CUDA)."""

from __future__ import annotations

import gc


def release_gpu_memory() -> None:
    gc.collect()
    try:
        import torch
    except ImportError:
        return
    if not torch.cuda.is_available():
        return
    try:
        torch.cuda.synchronize()
    except Exception:
        pass
    torch.cuda.empty_cache()
