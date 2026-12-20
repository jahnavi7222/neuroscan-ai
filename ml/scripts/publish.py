"""Bundle a trained model set, publish it, and refresh the Research dashboard data.

  python ml/scripts/publish.py --dataset oasis --version 1.0.0 \
      --resnet ml/runs/resnet18_oasis --swin ml/runs/swin_tiny_oasis --ensemble ml/runs/ensemble_oasis \
      [--hf-repo <user>/neuroscan-models] [--supabase --activate]

Steps:
 1. ml/artifacts/<version>/ <- {resnet18,swin_tiny}.onnx + .head.json, ensemble.json, MODEL_CARD.md
 2. --hf-repo   : upload the bundle to a (private) Hugging Face model repo   (env HF_TOKEN)
 3. --supabase  : upsert rows in public.model_versions (env SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
 4. always      : write apps/web/public/research/<dataset>.json for the static dashboard
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from alzmri.constants import CLASSES

REPO_ROOT = Path(__file__).resolve().parents[2]


def read_json(p: Path) -> dict | list | None:
    return json.loads(p.read_text()) if p.exists() else None


def supabase_request(method: str, path: str, body=None, prefer: str | None = None):
    url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + path
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req) as r:
        txt = r.read().decode()
        return json.loads(txt) if txt else None


def compact_metrics(m: dict) -> dict:
    keys = ("accuracy", "macro_precision", "macro_recall", "macro_f1", "macro_specificity",
            "weighted_f1", "macro_auc_ovr", "cross_entropy", "ece", "n")
    return {k: m.get(k) for k in keys}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--resnet", required=True)
    ap.add_argument("--swin", required=True)
    ap.add_argument("--ensemble", required=True)
    ap.add_argument("--hf-repo")
    ap.add_argument("--supabase", action="store_true")
    ap.add_argument("--activate", action="store_true", help="make these versions the active ones")
    ap.add_argument("--research-out", default=str(REPO_ROOT / "apps/web/public/research"))
    args = ap.parse_args()

    runs = {"resnet18": Path(args.resnet), "swin_tiny": Path(args.swin)}
    ens_dir = Path(args.ensemble)
    calib = read_json(ens_dir / "calibration.json")
    ens_metrics = read_json(ens_dir / "metrics.json")
    if calib is None or ens_metrics is None:
        raise SystemExit("run calibrate.py first")

    bundle = REPO_ROOT / "ml/artifacts" / args.version
    bundle.mkdir(parents=True, exist_ok=True)
    heads, run_metrics, histories, configs = {}, {}, {}, {}
    for name, run in runs.items():
        for suffix in (".onnx", ".head.json"):
            src = run / "export" / f"{name}{suffix}"
            if not src.exists():
                raise SystemExit(f"missing {src}; run export_onnx.py --run {run} --calibration ...")
            shutil.copy2(src, bundle / src.name)
        heads[name] = read_json(bundle / f"{name}.head.json")
        run_metrics[name] = read_json(run / "metrics.json")
        histories[name] = read_json(run / "history.json") or []
        configs[name] = read_json(run / "config.json") or {}

    ensemble_cfg = {
        "version": args.version,
        "dataset": args.dataset,
        "classes": list(CLASSES),
        "temperatures": calib["temperatures"],
        "weights": calib["ensemble_weights"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (bundle / "ensemble.json").write_text(json.dumps(ensemble_cfg, indent=2))

    e = ens_metrics["ensemble"]["test"]
    card = [
        f"# NeuroScan AI models v{args.version} ({args.dataset})", "",
        "Research/educational use only. Not a medical device. Trained on OASIS-derived data "
        "(non-commercial academic use; cite Marcus et al., 2007).", "",
        "| Model | Test acc | Macro-F1 | Macro AUC | ECE (calibrated) | Params | CPU ms |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in runs:
        c = ens_metrics[name]["test_calibrated"]
        card.append(f"| {name} | {c['accuracy']} | {c['macro_f1']} | {c['macro_auc_ovr']} | {c['ece']} | "
                    f"{heads[name]['num_params']:,} | {run_metrics[name].get('cpu_latency_ms')} |")
    card.append(f"| ensemble {calib['ensemble_weights']} | {e['accuracy']} | {e['macro_f1']} | "
                f"{e['macro_auc_ovr']} | {e['ece']} | — | — |")
    (bundle / "MODEL_CARD.md").write_text("\n".join(card) + "\n")
    print(f"bundle written to {bundle}")

    hf_revision = None
    if args.hf_repo:
        from huggingface_hub import HfApi

        api = HfApi()
        api.create_repo(args.hf_repo, repo_type="model", private=True, exist_ok=True)
        commit = api.upload_folder(repo_id=args.hf_repo, folder_path=str(bundle),
                                   path_in_repo=f"v{args.version}",
                                   commit_message=f"NeuroScan models v{args.version} ({args.dataset})")
        hf_revision = commit.oid
        print(f"uploaded to https://huggingface.co/{args.hf_repo} @ {hf_revision}")

    if args.supabase:
        rows = []
        for name in runs:
            rows.append({
                "name": name, "version": args.version, "dataset_name": args.dataset,
                "architecture": configs[name].get("model", name) + " (timm, 4-class head)",
                "hf_repo": args.hf_repo, "hf_revision": hf_revision,
                "onnx_sha256": heads[name]["onnx_sha256"], "input_size": heads[name]["input_size"],
                "num_params": heads[name]["num_params"], "temperature": calib["temperatures"][name],
                "metrics": compact_metrics(ens_metrics[name]["test_calibrated"]),
            })
        created = supabase_request("POST", "model_versions?on_conflict=name,version", rows,
                                   "resolution=merge-duplicates,return=representation")
        ids = {r["name"]: r["id"] for r in created}
        ens_row = {
            "name": "ensemble", "version": args.version, "dataset_name": args.dataset,
            "architecture": "weighted mean of temperature-scaled softmax",
            "hf_repo": args.hf_repo, "hf_revision": hf_revision,
            "ensemble_weights": calib["ensemble_weights"],
            "component_version_ids": [ids["resnet18"], ids["swin_tiny"]],
            "metrics": compact_metrics(e),
        }
        supabase_request("POST", "model_versions?on_conflict=name,version", [ens_row],
                         "resolution=merge-duplicates")
        if args.activate:
            for name in ("resnet18", "swin_tiny", "ensemble"):
                supabase_request("PATCH", f"model_versions?name=eq.{name}&is_active=is.true", {"is_active": False})
                supabase_request("PATCH", f"model_versions?name=eq.{name}&version=eq.{args.version}",
                                 {"is_active": True})
        print("model_versions updated in Supabase" + (" and activated" if args.activate else ""))

    manifests = REPO_ROOT / "data/manifests"
    research = {
        "dataset": args.dataset,
        "version": args.version,
        "generated_at": ensemble_cfg["created_at"],
        "classes": list(CLASSES),
        "split_summary": read_json(manifests / f"{args.dataset}_summary.json"),
        "leakage": read_json(manifests / f"{args.dataset}_leakage.json"),
        "ensemble_weights": calib["ensemble_weights"],
        "models": {},
    }
    for name in runs:
        research["models"][name] = {
            "params": heads[name]["num_params"],
            "cpu_latency_ms": run_metrics[name].get("cpu_latency_ms"),
            "best_epoch": heads[name]["best_epoch"],
            "temperature": calib["temperatures"][name],
            "history": histories[name],
            "test": ens_metrics[name]["test_calibrated"],
            "test_uncalibrated_ece": ens_metrics[name]["test_uncalibrated"]["ece"],
            "roc": run_metrics[name].get("test_roc"),
            "test_3class": run_metrics[name].get("test_3class"),
            "train_minutes": configs[name].get("train_minutes"),
            "gpu": configs[name].get("gpu"),
        }
    research["models"]["ensemble"] = {
        "test": e,
        "roc": ens_metrics["ensemble"].get("test_roc"),
        "test_3class": ens_metrics["ensemble"].get("test_3class"),
    }
    out = Path(args.research_out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.dataset}.json").write_text(json.dumps(research, indent=1))
    index_path = out / "index.json"
    index = read_json(index_path) or {"datasets": []}
    index["datasets"] = sorted(set(index["datasets"]) | {args.dataset})
    index_path.write_text(json.dumps(index, indent=1))
    print(f"research data written to {out / (args.dataset + '.json')}")


if __name__ == "__main__":
    main()
