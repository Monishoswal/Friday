# Performance Baseline (M0)

Measured on Windows 11 host (Python 3.13.14 x64, 8 GB RAM target machine).

## 1. Resource Consumption (Idle)
- **Startup Time**: 3.08 seconds (process spawn to full Tkinter UI initialization)
- **Idle RAM (Average RSS)**: 106.84 MB
- **Idle RAM (Peak RSS)**: 115.99 MB
- **Idle CPU (Average)**: 44.21% (measured over 10s window; high due to 60 FPS redraw loop + active background audio threads)

## 2. Command Latencies (`classify_and_route`)
- `what time is it`: 43.85 ms
- `play music`: 6.04 ms
- `open chrome`: 4.72 ms
- `timer 25m`: 4.02 ms
- `how are you`: 2.25 ms

## 3. Test Suite Baseline
- **Total Tests**: 80 passed, 0 failed, 0 blocked (duration: 77.25s)
- **Framework**: pytest 8.3.4
