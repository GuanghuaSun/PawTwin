# DINOv2 ViT-S/14 | Model notice

Copyright (c) Meta Platforms, Inc. and affiliates.

PawTwin uses the standard [facebook/dinov2-small repository at a fixed revision](https://huggingface.co/facebook/dinov2-small/tree/ed25f3a31f01632728cabb09d1542f84ab7b0056). See [Oquab et al., DINOv2](https://arxiv.org/abs/2304.07193), [the model card](https://huggingface.co/facebook/dinov2-small/blob/ed25f3a31f01632728cabb09d1542f84ab7b0056/README.md) and the [upstream terms](https://github.com/facebookresearch/dinov2/blob/7764ea0f912e53c92e82eb78a2a1631e92725fc8/README.md#license).

The external [checkpoint](https://huggingface.co/facebook/dinov2-small/blob/ed25f3a31f01632728cabb09d1542f84ab7b0056/pytorch_model.bin) was renamed from `pytorch_model.bin` to `dinov2-vision.bin` with no change to its bytes. Size is 88,297,097 bytes. Expected SHA-256 is `1051e25b2ed69ddad24f3c41e7b6eed6e7f7d012103ea227e47eb82e87dc2050`. Verify against the reviewed manifest before loading. Do not substitute a third-party pickle.

The [Apache License 2.0 text](DINOv2-LICENSE.txt) accompanies the notice. The application uses a local CPU inference path. The source package does not contain the weights. Keep copyright, attribution and applicable notices with authorized distributions and mark changes. Recheck upstream terms and NOTICE files for a different revision. No endorsement is implied.

[All third-party materials](../../THIRD_PARTY.md)
