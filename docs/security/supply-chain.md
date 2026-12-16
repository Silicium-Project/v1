# Supply chain

What enters a node or a package, and what checks it.

| Item | Source | Check |
|---|---|---|
| components | private repositories | exact commit pinned in `components.lock.json` |
| ONNX Runtime 1.31.1 | PyPI wheel | SHA-256 of the wheel and of the library (`tools/runtime/fetch_onnxruntime.py`) |
| embedding model and tokenizer | Hugging Face | SHA-256 before use (`sil-wl-embed`) |
| Rust, Go, npm dependencies | public registries | lock files; dependency checks in component CI |
| Windows installer | release workflow | Authenticode signature with the project certificate |
| update manifest | release workflow | OpenPGP signature verified by the application |
