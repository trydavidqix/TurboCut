# Improvement plan

> Historical document, from before this repository. The test suite it cites is not part of it; the current tests are in [`tests/`](../../tests).

## Delivered in this pass

1. Reproduce the two existing test failures and establish a reproducible browser and export workflow. Fix the fixture and the facecam estimator.
2. Close the upload commit and render publication races. Restrict command provider execution and finish a dependency advisory pass.
3. Bring the video search out of Options and into the composer. Validate timestamped frame evidence, allow silent uploads in visual mode and end every hook layer at 4 s.
4. Measure facecam and encoder changes on this PC. Provide NVENC as an explicit setting because its default quality settings enlarged the benchmark file.

## Remaining work, in order

| Priority | Work | Acceptance check |
|---|---|---|
| High | Replace whole-file PCM loading and per-block full transcript rewrites with bounded reads and an atomic checkpoint. Coordinate readers across cancellation and restart. | Process the same long media on Windows with bounded resident memory and bit-for-bit equivalent PCM samples. Exercise restart and cancellation halfway through. |
| High | Give long-running downloads and encodes a cooperative cancellation contract and ensure job artifacts and state commit together after recovery. | Put a job in each state, request cancellation or interrupt it, and verify workers stop within a measured deadline and only completed outputs survive. |
| Medium | Build a labelled set of spoken, silent, gameplay, chat and cross-window events. Measure per-provider retrieval and compare uniform sampling with scene/audio peaks and a second pass. | Publish top-K recall, false positives, boundary error, AI cost and wall time on a fixed dataset with and without visual evidence. |
| Medium | Extend picture search to long links with bounded source sections. Add overlap at block boundaries and rank matching clips across the whole requested range. | Find a known event near a boundary and in a late section without fetching the full link when only segments are needed. |
| Medium | Add protocol smoke tests for real Antigravity and provider end-to-end checks using an explicitly budgeted test account. Audit shared CLI identity and managed policies. | Verify real authentication, schema, error and timeout behavior without posting to external accounts. |
| Medium | Add CI for Linux/Docker, Windows and the supported Python range. Introduce structured diagnostics by stage and a preflight for deployment dependencies. | Re-run the suite against both SQLite and PostgreSQL and capture startup, memory and elapsed-time metrics per stage. |
| Later | Split the largest modules by existing domain boundaries and consider durable leases when multiple app processes are needed. Measure UI flows and accessibility across more devices. | Keep current APIs, data and workflows compatible while proving restart, permissions and queue behavior in integration tests. |
