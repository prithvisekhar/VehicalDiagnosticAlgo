# ABOUTME: Exports an RF-DETR Nano checkpoint to the ONNX contract that vehicaldiag.camera reads.
# ABOUTME: Run: python training/export.py CHECKPOINT OUT.onnx (training environment, see README.md).
import argparse
from copy import deepcopy
from pathlib import Path

import torch
from rfdetr import RFDETRNano


class Dets6(torch.nn.Module):
    """RGB 0-255 images in, [x1, y1, x2, y2, score, class_id] rows out, coordinates 0-1."""

    def __init__(self, network, classes):
        super().__init__()
        self.network, self.classes = network, classes
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def forward(self, image):
        boxes, logits = self.network((image / 255 - self.mean) / self.std)[:2]
        # the slots after the named classes are background
        score, label = logits[..., : self.classes].sigmoid().max(dim=-1, keepdim=True)
        centre, size = boxes[..., :2], boxes[..., 2:]
        return torch.cat([centre - size / 2, centre + size / 2, score, label.float()], dim=-1)


def dets6(model, classes):
    network = deepcopy(model.model.model).cpu().eval()
    network.export()
    return Dets6(network, classes).eval()


def export_dets6(model, out, classes):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with torch.no_grad():
        torch.onnx.export(dets6(model, classes), torch.zeros(1, 3, 384, 384), str(out), opset_version=17,
                          input_names=["image"], output_names=["dets6"], dynamo=False)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export a fine-tuned checkpoint to ONNX.")
    parser.add_argument("checkpoint", type=Path, help="a checkpoint written by training/train.py")
    parser.add_argument("out", type=Path)
    parser.add_argument("--classes", type=int, default=4)
    args = parser.parse_args(argv)
    model = RFDETRNano(pretrain_weights=str(args.checkpoint), num_classes=args.classes)
    print(export_dets6(model, args.out, args.classes))


if __name__ == "__main__":
    main()
