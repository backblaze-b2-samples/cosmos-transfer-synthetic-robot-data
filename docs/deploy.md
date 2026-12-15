<!-- last_verified: 2026-12-15 -->
# Deploy

This sample needs a CUDA host for real generation, so it ships no hosted
deployment target. Run it locally with the stub generator, or on one GPU host
following [infra/gpu-vm/README.md](../infra/gpu-vm/README.md): the API and the
web app run on that host and you reach the UI through an SSH tunnel.

Configure the [B2 bucket and credentials](setup-b2.md) first. The API has no
authentication and bucket-wide access through its key, so use an isolated test
bucket and a scoped application key, and never expose the host's ports
publicly. An authorized human must approve creating, and must destroy, any
paid GPU host.

<!-- gen:begin deploy-targets -->
This app has no configured deployment targets.
<!-- gen:end deploy-targets -->
