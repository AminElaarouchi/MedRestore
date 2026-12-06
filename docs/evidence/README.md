# Published evidence snapshots

These files were copied byte-for-byte from the completed local MedRestore runs. They are small enough for Git and let contributors inspect the frozen decisions and regenerate the scientific article without access to the training machine. They do **not** replace the full local experiment archives.

- `data/dataset-manifest.json`: audited official archive, source indices, exact duplicate policy and image hashes. Its original byte hash is required by the frozen campaign. Do not regenerate it in place when reproducing that campaign: `tools/audit_dataset.py` writes a new `createdAt` value.
- `campaign/`: completion status, pre-test decision freeze, validation summary and nine verified checkpoint metadata rows. The freeze SHA-256 is `2099a251d73367035955c9c158ff306dc95c7936c9d061be6faf954fa0fa7c69`.
- `test/`: completion status, evaluation declaration, means by noise and run, paired bootstrap differences, raw latency measurements and archive hashes.
- `figures/`: four figures copied from the executed campaign and final test reports.

The official `pneumoniamnist_64.npz`, per-image test PNG/CSV archives, full training histories, optimizer states and model weights remain outside Git. Their absence limits independent recomputation of every result from the repository alone. In particular, checkpoints are not approved for serving. See [`../TEST_RESULTS.md`](../TEST_RESULTS.md) and [`../CAMPAIGN_RESULTS.md`](../CAMPAIGN_RESULTS.md) for methods and limitations.

`tools/build_scientific_report.py` reads these snapshots and generates `output/pdf/MedRestore_Smart_Article_Scientifique.pdf`. That action does not train a model or rerun the test.
