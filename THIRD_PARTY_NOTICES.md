# Third-party notices

Built on NVIDIA Cosmos. Generation uses NVIDIA Cosmos-Transfer2.5 models, licensed under the NVIDIA Open Model License (rows below).

This repository's own code is MIT-licensed ([LICENSE](LICENSE)). The components
below are not part of that license. Model weights are downloaded from
`huggingface.co` at their pinned revisions on the GPU host, and the upstream
code is cloned there, not vendored. The only upstream file committed here is
the fixture clip `examples/cosmos-fixture-clip/robot_input.mp4` (Apache-2.0),
shipped with a copy of that license in `examples/cosmos-fixture-clip/LICENSE`;
see [ASSETS.md](ASSETS.md).

| item | license | source | note |
|---|---|---|---|
| nvidia-cosmos/cosmos-transfer2.5 code (v1.5.4) | Apache-2.0 | https://github.com/nvidia-cosmos/cosmos-transfer2.5/blob/45c6f0fb4c21d4bed8907a1e153326ad4b6686c0/LICENSE | Cloned at commit `45c6f0fb4c21d4bed8907a1e153326ad4b6686c0` by `infra/gpu-vm/setup_cosmos.sh`; run as a subprocess, not vendored. |
| nvidia/Cosmos-Transfer2.5-2B weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | Revision `b67b64abda3801a9aceddbff2bdb86126c06db74`, gated. The license permits commercial use; bypassing or disabling its safety guardrails terminates the rights it grants. |
| nvidia/Cosmos-Predict2.5-2B tokenizer weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | Revision `f176dc95b4a70f53ce01c4b302851595e7322b00` (`tokenizer.pth`), gated. |
| nvidia/Cosmos-Reason1-7B weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | Revision `3210bec0495fdc7a8d3dbb8d58da5711eab4b423`, text encoder. |
| nvidia/Cosmos-Guardrail1 weights | NVIDIA Open Model License | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ | Revision `d6d4bfa899a71454a700907664f3e88f503950cf`, gated; blocklist, video safety filter, face blur. |
| Qwen/Qwen3Guard-Gen-0.6B weights | Apache-2.0 | https://huggingface.co/Qwen/Qwen3Guard-Gen-0.6B | Revision `fada3b2f655b89601929198343c94cd2f64d93cc`, prompt guardrail; pinned by the setup script (upstream loads it without a revision). |
| google/siglip-so400m-patch14-384 weights | Apache-2.0 | https://huggingface.co/google/siglip-so400m-patch14-384 | Revision `9fdffc58afc957d1a03a25b10dba0329ab15c2a3`, video guardrail embeddings; pinned by the setup script. |
| google/siglip2-so400m-patch16-naflex weights | Apache-2.0 | https://huggingface.co/google/siglip2-so400m-patch16-naflex | Revision `cc24074f717b612951c2dead130904ab9b65a81e`, image-context conditioner of the control model; pinned by the setup script. |
| robot_example fixture clip (cosmos-transfer2.5 assets) | Apache-2.0 | https://github.com/nvidia-cosmos/cosmos-transfer2.5/tree/45c6f0fb4c21d4bed8907a1e153326ad4b6686c0/assets/robot_example | `robot_input.mp4` (SHA-256 `a086d31adfaf96569a793f2a911ddb7bec56c992610eaf8b37519acadfd16608`), committed as `examples/cosmos-fixture-clip/robot_input.mp4` (see [ASSETS.md](ASSETS.md)), and `robot_prompt.txt`, which `pnpm fixtures:fetch` downloads at run time and is not committed. |
| boto3 | Apache-2.0 | https://github.com/boto/boto3/blob/develop/LICENSE | API dependency. |
| opencv-python-headless (bundles FFmpeg under LGPL-2.1) | Apache-2.0 | https://github.com/opencv/opencv-python/blob/4.x/LICENSE.txt | Canny edge controls; its wheel ships `LICENSE-3RD-PARTY.txt` for the bundled libraries. |
| imageio-ffmpeg | BSD-2-Clause | https://github.com/imageio/imageio-ffmpeg/blob/master/LICENSE | Decode, encode, remux and tag reads. |
| FFmpeg binary bundled by imageio-ffmpeg | GPL-2.0-or-later | https://ffmpeg.org/legal.html | The bundled build is configured with `--enable-gpl` and libx264 (checked with `ffmpeg -version` and `ffmpeg -L` on imageio-ffmpeg 0.8.2, FFmpeg 9.0). It runs as a separate executable; redistributing it carries the GPL obligations. |
| PyTorch (Cosmos venv on the GPU host) | BSD-3-Clause | https://github.com/pytorch/pytorch/blob/main/LICENSE | Installed by `uv sync` in the upstream venv only; not an API dependency. |

Third-party media: the only file committed is the fixture clip above, `examples/cosmos-fixture-clip/robot_input.mp4`; its source and license are listed in [ASSETS.md](ASSETS.md).
