# ADR-0004: CPU-First Execution & Resource Scheduling

- **Status:** Accepted
- **Date:** 2026-12-03
- **Context:** Target workstation hardware is Intel Core i5-13400 (10 cores / 16 threads), 32 GB RAM, Intel UHD Graphics 730 (integrated), **no NVIDIA GPU / CUDA**. Many end users producing Suno music on Windows laptops/desktops also lack NVIDIA GPUs.
- **Decision:**
  1. Every core and P0/P1 engine must run reliably on **CPU-only** hardware.
  2. The Job Manager enforces concurrency limits: `max_parallel_heavy_jobs = 1` (separation, ASR, transcription) and `max_parallel_light_jobs = 2`, with configurable `cpu_threads` (default `cpu_count - 2`) so the OS and UI remain responsive.
  3. When CUDA is detected on a user's machine in the future, engines may opt into `cuda` execution providers transparently, with automatic CPU fallback.
  4. Never load multiple heavy models simultaneously in memory; worker subprocesses release RAM immediately upon exit.
- **Consequences:** Predictable memory/CPU usage, zero OOM crashes, honest runtime expectations on CPU hardware.
