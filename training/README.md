# Training the pothole detector

Needs an NVIDIA GPU. Keep the environment, data and checkpoints outside the repository:

```bash
uv venv --python 3.12 ../pothole-training/.venv
uv pip install --python ../pothole-training/.venv -r training/requirements.in --torch-backend=auto
```

Activate that environment, then `pip install` is not needed for the package: run the scripts from the repository root.

- `python training/export.py CHECKPOINT OUT.onnx` writes the model in the format `vehicaldiag.camera` reads.

The plan is in `docs/superpowers/plans/2026-12-28-pothole-finetune.md`.
