# Gaia v0.28 — full import

Archive SHA-256: `95ed992bc7033559ec3a8adba7ca4ed9daa7281981bb4116c9e5984ed20c6e19`. 99 archive files byte-checked; 20 numeric fields and original map verified. Tests: see IMPORT_QA.txt. Independent Python geography research; no main/runtime integration.

Branch: `research/gaia-geography`; directory: `tools/gaia_geography/`. Entry point: README.md. Continue from this branch, preserve existing data and tests.

## Acceptance checkpoints
- CI 868: complete import, remote c4955fe0a73fb94a1dfd964dcf3d7e6675acb307.
- CI 869: GAIA-QA-02 PASS on 5ec17ac84706b7199d6d02efbb9300e76f37e7f1; 99/99 archive files and Git blobs SHA-256 matched, 20/20 arrays, 325 stratified samples, 174/174 regression tests. See GAIA_QA_02.md. Physical projection and ring gravity support remain unresolved. Next: GAIA-QA-03.

- GAIA-QA-03 started: see GAIA_QA_03.md; two reviewed code fixes, independent baseline check and atmosphere tests. Not yet accepted.

- CI 873 accepted QA03A: 181/181, 480 scenarios. QA03B shared stock arithmetic, local 188/188; Worker acceptance pending.
