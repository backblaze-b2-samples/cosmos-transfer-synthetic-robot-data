"""Command-line access to the pipeline, without the UI.

Runs every command through the same service layer the API uses, synchronously,
and prints JSON. Used for seeding captures, the GPU validation run and scripted
releases.

    python scripts/cosmos_data.py fetch-fixtures --robot fixture-arms --session fabric-01
    python scripts/cosmos_data.py seed-capture --robot lab-arm --session s1 --file clip.mp4 \
        --source "lab capture 2026-01-04" --license CC-BY-4.0
    python scripts/cosmos_data.py run --robot fixture-arms --session fabric-01 \
        --source robot-data/capture/fixture-arms/fabric-01/robot_input.mp4 \
        --prompt "The same two robot arms folding blue fabric, under warm evening light" --seed 2025
    python scripts/cosmos_data.py publish --dataset robot-fabric-synthetic --run-id <run_id>
    python scripts/cosmos_data.py releases [--dataset robot-fabric-synthetic]
    python scripts/cosmos_data.py verify --dataset robot-fabric-synthetic --version 1
    python scripts/cosmos_data.py replay --run-id <run_id> --clip-id <clip_id>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(API_ROOT.parents[1] / ".env")

from pydantic import BaseModel  # noqa: E402

from app.repo.cosmos_preflight import check_smoke_unset  # noqa: E402
from app.service import captures, jobs, releases, runs  # noqa: E402
from app.service.errors import ServiceError  # noqa: E402
from app.types import CreateRunRequest, PublishReleaseRequest, Variation  # noqa: E402


def emit(value: object) -> None:
    if isinstance(value, BaseModel):
        text = value.model_dump_json(indent=2)
    elif isinstance(value, list):
        text = json.dumps([v.model_dump(mode="json") if isinstance(v, BaseModel) else v
                           for v in value], indent=2)
    else:
        text = json.dumps(value, indent=2)
    sys.stdout.write(text + "\n")


def cmd_seed_capture(a: argparse.Namespace) -> object:
    return captures.seed_capture(Path(a.file), a.robot, a.session, source=a.source,
                                 license=a.license, name=a.name)


def cmd_fetch_fixtures(a: argparse.Namespace) -> object:
    with tempfile.TemporaryDirectory() as tmp:
        return captures.fetch_fixtures(a.robot, a.session, Path(tmp))


def cmd_run(a: argparse.Namespace) -> object:
    prompts = list(a.prompt or [])
    if a.fixture_prompt:
        with tempfile.TemporaryDirectory() as tmp:
            prompts.append(captures.fixture_prompt(Path(tmp)))
    seeds = a.seed or [2025]
    if not prompts:
        raise SystemExit("give --prompt (repeatable) or --fixture-prompt")
    if len(seeds) == 1:
        seeds = seeds * len(prompts)
    if len(prompts) == 1:
        prompts = prompts * len(seeds)
    if len(seeds) != len(prompts):
        raise SystemExit("--seed and --prompt counts must match (or one of them be single)")
    req = CreateRunRequest(
        name=a.name, robot=a.robot, session=a.session, source_keys=a.source,
        variations=[Variation(prompt=p, negative_prompt=a.negative_prompt, seed=s)
                    for p, s in zip(prompts, seeds, strict=True)])
    return runs.create_run(req)


def cmd_publish(a: argparse.Namespace) -> object:
    return releases.publish(PublishReleaseRequest(dataset=a.dataset, run_id=a.run_id))


def cmd_releases(a: argparse.Namespace) -> object:
    return releases.list_releases(a.dataset)


def cmd_verify(a: argparse.Namespace) -> object:
    return releases.verify_release(a.dataset, a.version)


def cmd_replay(a: argparse.Namespace) -> object:
    return runs.replay_entry(a.run_id, a.clip_id)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("seed-capture", help="upload a local clip as a capture, with its SHA-256")
    s.add_argument("--robot", required=True)
    s.add_argument("--session", required=True)
    s.add_argument("--file", required=True)
    s.add_argument("--name")
    s.add_argument("--source", required=True, help="where the clip came from")
    s.add_argument("--license", required=True, help="license of the clip, e.g. CC-BY-4.0")
    s.set_defaults(fn=cmd_seed_capture)

    s = sub.add_parser("fetch-fixtures", help="download the pinned fixture clip and seed it")
    s.add_argument("--robot", default="fixture-arms")
    s.add_argument("--session", default="fabric-01")
    s.set_defaults(fn=cmd_fetch_fixtures)

    s = sub.add_parser("run", help="generate synthetic variations (blocks until done)")
    s.add_argument("--robot", required=True)
    s.add_argument("--session", required=True)
    s.add_argument("--source", required=True, action="append", help="capture key (repeatable)")
    s.add_argument("--prompt", action="append", help="variation prompt (repeatable)")
    s.add_argument("--fixture-prompt", action="store_true",
                   help="add the upstream prompt that ships with the fixture clip")
    s.add_argument("--negative-prompt")
    s.add_argument("--seed", type=int, action="append", help="variation seed (repeatable)")
    s.add_argument("--name")
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser("publish", help="publish a complete run as the next release version")
    s.add_argument("--dataset", required=True)
    s.add_argument("--run-id", required=True)
    s.set_defaults(fn=cmd_publish)

    s = sub.add_parser("releases", help="list releases")
    s.add_argument("--dataset")
    s.set_defaults(fn=cmd_releases)

    s = sub.add_parser("verify", help="re-check every object of a release against _SUCCESS.json")
    s.add_argument("--dataset", required=True)
    s.add_argument("--version", type=int, required=True)
    s.set_defaults(fn=cmd_verify)

    s = sub.add_parser("replay", help="re-run one manifest entry with the same settings")
    s.add_argument("--run-id", required=True)
    s.add_argument("--clip-id", required=True)
    s.set_defaults(fn=cmd_replay)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    # Same refusal as the API: COSMOS_SMOKE turns the upstream guardrails off.
    smoke = check_smoke_unset(dict(os.environ))
    if smoke:
        sys.stderr.write(f"error: {smoke[0]}\n")
        return 1
    jobs.set_inline(True)  # the CLI waits for each run instead of queueing it
    try:
        result = args.fn(args)
    except ServiceError as e:
        sys.stderr.write(f"error: {e.detail}\n")
        return 1
    emit(result)
    if args.command == "verify" and not getattr(result, "ok", True):
        return 2
    if args.command in ("run", "replay") and getattr(result, "status", "") == "failed":
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
