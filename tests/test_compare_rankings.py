import importlib.util
import json
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "compare_rankings", Path(__file__).resolve().parent.parent / "scripts" / "compare_rankings.py"
)
cr = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = cr
spec.loader.exec_module(cr)


def write_case(folder, case_id, region_box, rank_lik, rank_cov, in_reach=5, nodrift=False):
    suffix = "-nodrift" if nodrift else ""
    payload = {
        "case": case_id,
        "box": list(region_box),
        "vessels_within_reach": in_reach,
        "reported_rank_likelihood": rank_lik,
        "reported_rank_coverage": rank_cov,
    }
    (folder / f"case-{case_id}{suffix}.json").write_text(json.dumps(payload))


def test_load_cases_ignores_sidecars(tmp_path):
    (tmp_path / "case-1.json").write_text("{}")
    (tmp_path / "case-1-sources.json").write_text("{}")
    (tmp_path / "case-1-ais.json").write_text("{}")
    (tmp_path / "case-1-forcing.json").write_text("{}")
    (tmp_path / "case-2-nodrift.json").write_text("{}")
    assert [p.name for p in sorted(tmp_path.glob("case-*.json"))]  # sanity
    assert len(cr.load_cases(tmp_path, "")) == 1
    assert len(cr.load_cases(tmp_path, "-nodrift")) == 1


def test_region_split_and_aggregate(tmp_path):
    # Norway box (east longitude) vs US box (negative longitude)
    norway = (10.0, 59.0, 11.0, 60.0)
    us = (-40.0, 50.0, -39.0, 51.0)
    write_case(tmp_path, 1, norway, 1, 2)
    write_case(tmp_path, 2, norway, 3, 1)
    write_case(tmp_path, 3, us, 2, 4, in_reach=0)  # excluded from ranks
    write_case(tmp_path, 4, us, 5, 3)

    result = cr.run(tmp_path)
    assert result["with_drift"]["cases"] == 4
    agg = result["with_drift"]["likelihood"]
    assert agg["cases"] == 3  # case 3 excluded (no vessels in reach)
    assert agg["top1"] == 1
    assert agg["top3"] == 2
    assert agg["median_rank"] == 3
    assert set(result["with_drift"]["by_region"]) == {"Norway", "US waters"}
    assert result["with_drift"]["by_region"]["Norway"]["likelihood"]["top1"] == 1
    assert result["with_drift"]["by_region"]["US waters"]["coverage"]["top1"] == 0


def test_without_drift_loaded_separately(tmp_path):
    norway = (10.0, 59.0, 11.0, 60.0)
    write_case(tmp_path, 1, norway, 2, 4, nodrift=True)
    write_case(tmp_path, 2, norway, 1, 1)  # with-drift only
    result = cr.run(tmp_path)
    assert result["without_drift"]["cases"] == 1
    assert result["without_drift"]["likelihood"]["top1"] == 0
    assert result["with_drift"]["cases"] == 1


def test_summary_files_are_included(tmp_path):
    (tmp_path / "cases-summary.json").write_text(
        json.dumps(
            {
                "drift_applied": True,
                "attempted": 2,
                "completed": 2,
                "all": {"named_vessel_in_open_ais": 1, "likelihood_top1": 1, "likelihood_top3": 2},
            }
        )
    )
    result = cr.run(tmp_path)
    assert "summaries" in result
    assert result["summaries"]["cases-summary.json"]["drift_applied"] is True
    assert result["summaries"]["cases-summary.json"]["likelihood_top1"] == 1


def test_cli_writes_output(tmp_path):
    norway = (10.0, 59.0, 11.0, 60.0)
    write_case(tmp_path, 1, norway, 1, 2)
    out = tmp_path / "report.json"
    import subprocess
    import sys

    subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parent.parent / "scripts" / "compare_rankings.py"),
            str(tmp_path),
            "--output",
            str(out),
        ],
        check=True,
    )
    assert out.exists()
    data = json.loads(out.read_text())
    assert data["with_drift"]["likelihood"]["top1"] == 1


def test_paired_comparison_keeps_unranked_cases_in_denominator(tmp_path):
    box = (10, 59, 11, 60)
    write_case(tmp_path, 1, box, None, 2)
    write_case(tmp_path, 1, box, 1, 2, nodrift=True)
    write_case(tmp_path, 2, box, 1, 1)
    paired = cr.run(tmp_path)["paired"]
    assert paired["reviewed"] == 1
    assert paired["with_drift"]["likelihood"]["reviewed"] == 1
    assert paired["with_drift"]["likelihood"]["top1"] == 0
    assert paired["without_drift"]["likelihood"]["top1"] == 1
