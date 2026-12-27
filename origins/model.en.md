# DINOv2 small weights for PawTwin CPU retrieval

Frozen ViT-S/14 checkpoint, model provenance and upstream license.

## Origin and contents

Copyright (c) Meta Platforms, Inc. and affiliates. The checkpoint comes from [facebook/dinov2-small](https://huggingface.co/facebook/dinov2-small/tree/ed25f3a31f01632728cabb09d1542f84ab7b0056). This input keeps three files together.

- `dinov2-vision.bin` is the [original pytorch_model.bin](https://huggingface.co/facebook/dinov2-small/blob/ed25f3a31f01632728cabb09d1542f84ab7b0056/pytorch_model.bin) renamed without changing the weight bytes. Its size is 88,297,097 bytes. SHA-256 `1051e25b2ed69ddad24f3c41e7b6eed6e7f7d012103ea227e47eb82e87dc2050`.
- `MODEL.md` gives provenance, the pinned revision and attribution.
- `DINOv2-LICENSE.txt` contains the upstream [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). The license snapshot is from [Meta's DINOv2 repository](https://github.com/facebookresearch/dinov2/blob/7764ea0f912e53c92e82eb78a2a1631e92725fc8/LICENSE).

## Terms and scope

[Meta identifies the standard DINOv2 models](https://github.com/facebookresearch/dinov2/blob/7764ea0f912e53c92e82eb78a2a1631e92725fc8/README.md#license) as Apache 2.0. Preserve the applicable attribution, notices and license when redistributing. Mark any subsequent changes. No endorsement or new rights to trademarks are implied. The upstream checkpoint notice applies to the checkpoint. The project provenance text, the separate photograph collection and the notebook have their own attribution and rights boundaries.

## Intended use and limits

The PawTwin notebook checks the expected hashes, loads the checkpoint on CPU with weights-only loading and represents each image by 384 values. It compares same-species gallery portraits with cosine similarity. The model remains frozen. No training, preference labels or network calls are needed to run inference. Verify the source and digest before loading a file. Do not substitute another model with the same filename.

Similarity depends on the image, crop and reference gallery. It cannot identify a pet or prove that a person will like the result. See [Oquab et al., DINOv2](https://arxiv.org/abs/2304.07193) for the original research.
