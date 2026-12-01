# Kaggle notebook cells — block 2.3 (llama.cpp on GPU, layer offloading)

Platform: Kaggle, **GPU T4 x2**, Internet On. If the session was reset, first run 2.2 **Cell A** and **Cell B**
from [kaggle-cells-2.1-2.2.md](kaggle-cells-2.1-2.2.md) — localbench uses Ollama to locate the GGUF blobs.

## Problems hit while building (2026-12-01)

| Symptom | Cause | Fix |
|---|---|---|
| `CMake Generate step failed` … `Target "ggml-cuda" links to: CUDA::cuda_driver but the target was not found` | CMake found the CUDA **toolkit** (nvcc 13.0) but not the **driver library** `libcuda.so`; on Kaggle it lives in `/usr/local/nvidia/lib64/` | pass `-DCUDA_cuda_driver_LIBRARY=/usr/local/nvidia/lib64/libcuda.so` (fallback: `-DGGML_CUDA_NO_VMM=ON`) |
| `No such file or directory: /kaggle/working/llama.cpp`, `getcwd` errors | session restarted → files wiped, shell inside a deleted folder | `%cd /kaggle/working`, clone again if missing |
| `ccache not found` | warning only | `-DGGML_CCACHE=OFF` |

## Cell D — build llama.cpp b12864 with CUDA for the T4 only (~10–20 min)

```python
import time, glob, os
%cd /kaggle/working
if not os.path.isdir("/kaggle/working/llama.cpp"):
    !git -c advice.detachedHead=false clone -q --depth 1 --branch b12864 https://github.com/ggml-org/llama.cpp /kaggle/working/llama.cpp
%cd /kaggle/working/llama.cpp
!git log -1 --format="llama.cpp commit %h"

libcuda = (sorted(glob.glob("/usr/local/nvidia/lib64/libcuda.so")) +
           sorted(glob.glob("/usr/lib/x86_64-linux-gnu/libcuda.so*")))[0]
print("using driver library:", libcuda)

!rm -rf build
t = time.time()
!cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DLLAMA_CURL=OFF -DGGML_CCACHE=OFF -DCMAKE_BUILD_TYPE=Release -DCUDA_cuda_driver_LIBRARY={libcuda} > /kaggle/working/cmake.log 2>&1; tail -2 /kaggle/working/cmake.log
!cmake --build build --target llama-server -j 4 > /kaggle/working/build.log 2>&1; tail -2 /kaggle/working/build.log
print(f"build took {(time.time()-t)/60:.1f} min")
!./build/bin/llama-server --version
```

Expect: commit `2924a0e26` (same as the laptops), `Build files have been written to`, a version line.

## Cell E — the layers experiment (~10–15 min)

```python
!rm -rf /kaggle/working/localmind && git clone -q https://github.com/ianMuchesia/localmind.git /kaggle/working/localmind
%cd /kaggle/working/localmind/inference-lab/benchmarks
!CUDA_VISIBLE_DEVICES=0 BENCH_MACHINE_LABEL=kaggle-t4-ngl LLAMACPP_BIN_DIR=/kaggle/working/llama.cpp/build/bin python -m localbench --engines llamacpp --quants Q4_K_M --gpu-layers 0,9,18,27,99
!cd /kaggle/working && zip -qr kaggle-t4-ngl-results.zip localmind/inference-lab/results && ls -la kaggle-t4-ngl-results.zip
```

Expect: one summary row per `ngl` value; decode/s and VRAM MiB rising with ngl.
Download the zip from Kaggle's Output panel; copy the new `results/…-kaggle-t4-ngl/` folder into `inference-lab/results/`.
