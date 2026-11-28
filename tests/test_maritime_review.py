import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_shipped_desk_has_the_review_template_and_its_three_historical_cases():
    page = (ROOT / "app/index.html").read_text()
    template = (ROOT / "scripts/second_look_template.html").read_text()
    prefix, suffix = template.split("/*DATA*/null")
    assert page.startswith(prefix) and page.endswith(suffix)
    data = json.loads(page[len(prefix) : -len(suffix)])

    slick = next(c for c in data["cases"]["cases"] if c["id"] == 3697473)
    assert slick["ships"] and slick["lines"] and slick["rank"] == 1
    brighton = next(c for c in data["fishing"]["cases"] if c["key"] == "C")
    assert "Brighton" in brighton["title"] and len(brighton["events"]) == 3
    oslo = next(region for region in data["sweep"] if region["key"] == "oslo")
    scene = next(p for p in oslo["passes"] if p["scene"] == "S2B_32VNM_20240521_0_L2A")
    assert scene["summary"]["objects_without_ais"] == 59
    assert scene["image"].startswith("data:image/")


@pytest.mark.parametrize("mode", ["assisted", "sources"])
def test_reviewer_commits_a_choice_before_each_reference(tmp_path, mode):
    chromium = shutil.which("chromium")
    if not chromium:
        pytest.skip("Chromium is required for the offline UI exercise")
    page = (ROOT / "app/index.html").read_text()
    script = """
    <script>
    const checks = [];
    const check = condition => { if (!condition) throw Error('failed check ' + checks.length); checks.push(true); };
    check(!$('review').hidden && $('review-queue').children.length === 3);
    check($('review-context').hidden === (reviewMode === 'sources'));
    for (const [i, choice] of ['pollution', 'gear', 'harbour'].entries()) {
      $('review-queue').children[i].click();
      $('review-form').requestSubmit();
      check($('review-result').hidden && !$('review-answer').textContent);
      $('review-choice').value = choice;
      $('review-form').requestSubmit();
      check(!$('review-result').hidden && $('review-form').hidden && $('review-answer').textContent);
    }
    $('review-queue').firstChild.click();
    check(!$('review-result').hidden);
    const entries = $('review-log').value.trim().split('\\n').map(line => JSON.parse(line));
    check(entries.length === 3 && entries.every(e => e.view === reviewMode && e.seconds >= 0));
    document.body.replaceChildren(document.createTextNode('review-exercise-passed'));
    </script>
    """
    offline = tmp_path / "desk.html"
    offline.write_text(page.replace("</body>", script + "</body>"))
    run = subprocess.run(
        [
            chromium,
            "--headless",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-background-networking",
            "--host-resolver-rules=MAP * ~NOTFOUND",
            f"--user-data-dir={tmp_path / 'profile'}",
            "--dump-dom",
            offline.as_uri() + "?review=" + mode,
        ],
        capture_output=True,
        timeout=30,
        check=True,
    )
    assert b'<body class="review-trial">review-exercise-passed' in run.stdout
