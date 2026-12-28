# ABOUTME: Fine-tunes RF-DETR Nano on the prepared RDD2022 India folders.
# ABOUTME: Run: python training/train.py DATA_FOLDER/coco OUT_FOLDER [--epochs N]
import argparse
from pathlib import Path

from rfdetr import RFDETRNano


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fine-tune the pothole detector.")
    parser.add_argument("data", type=Path, help="the coco folder written by prepare.py")
    parser.add_argument("out", type=Path, help="folder for checkpoints and logs")
    parser.add_argument("--epochs", type=int, default=50)
    args = parser.parse_args(argv)
    last = args.out / "last.ckpt"
    # starts from Roboflow's COCO weights; continues from last.ckpt if a run was interrupted
    RFDETRNano().train(
        dataset_dir=str(args.data), output_dir=str(args.out), epochs=args.epochs, batch_size="auto",
        early_stopping=True, seed=42, run_test=False, resume=str(last) if last.exists() else None)


if __name__ == "__main__":
    main()
