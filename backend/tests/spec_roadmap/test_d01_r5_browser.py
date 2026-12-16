import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import test_d01_r5_evidence_ui as ui_tests
from scripts import generate_roadmap


def chrome_executable() -> str:
    configured = os.environ.get("CHROME_BIN")
    if configured:
        executable = shutil.which(configured)
        if not executable:
            pytest.fail(f"CHROME_BIN does not point to an executable: {configured}")
        return executable
    for candidate in (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ):
        executable = shutil.which(candidate)
        if executable:
            return executable
    pytest.fail(
        "Chrome or Chromium is required for roadmap browser tests; set CHROME_BIN"
    )


@pytest.mark.parametrize(
    ("evidence", "skipped"),
    [
        ("verified", False),
        ("tests_failing", False),
        ("missing_tests", False),
        ("not_run", False),
        ("verified", True),
    ],
)
def test_dashboard_evidence_and_navigation_in_browser(
    tmp_path: Path, evidence: str, skipped: bool
) -> None:
    roadmap = ui_tests.roadmap_with_separate_evidence()
    roadmap["mainline"]["testsSkipped"] = skipped
    for module in roadmap["mainline"]["modules"]:
        if module["slug"] == "auth-rbac":
            first = next(item for item in module["decisions"] if item["id"] == "D-01")
            first["evidence_status"] = evidence
    verified_count = 2 if evidence == "verified" else 1
    roadmap["mainline"]["stats"]["verified"] = verified_count
    template = generate_roadmap.TEMPLATE_PATH.read_text(encoding="utf-8")
    page = generate_roadmap.render_html(roadmap, template)
    checks = """
<script>
(() => {
  const failures = [];
  const check = (condition, message) => { if (!condition) failures.push(message); };
  try {
    const skipped = SKIPPED;
    const firstVerified = FIRST_VERIFIED;
    const verifiedCount = VERIFIED_COUNT;
    const graph = document.querySelector("#dependency-graph");
    const first = graph.querySelector('a[href="#auth-rbac-D-01"]');
    const missingLocal = graph.querySelector('a[href="#auth-rbac-D-02"]');
    const green = graph.querySelectorAll(".graph-node.complete");
    const stats = document.querySelector("#stats").innerText;
    const firstCard = document.querySelector("#auth-rbac-D-01").innerText;
    const secondCard = document.querySelector("#auth-rbac-D-02").innerText;
    check(first && missingLocal, "mainline graph nodes must exist");
    check(green.length === (skipped ? 0 : verifiedCount),
      "graph must match verified evidence");
    if (!skipped) {
      if (firstVerified) {
        const fill = getComputedStyle(first.querySelector("rect")).fill;
        const rgb = fill.match(/\\d+/g).map(Number);
        check(rgb[1] > rgb[0] && rgb[1] > rgb[2],
          "verified graph node must be green");
        check(first.getAttribute("aria-label").includes("release r1 · Verified"),
          "graph must expose the verified revision to assistive technology");
        check(firstCard.includes("release r1 · Verified"),
          "card must show main revision");
      } else {
        check(!first.querySelector(".graph-node.complete"),
          "unverified graph node must not be green");
        check(!firstCard.includes("release r1 · Verified"),
          "unverified decision must not have a verified badge");
      }
      check(stats.includes(`${verifiedCount}\\nVerified on release`),
        "mainline count must be shown");
      check(firstCard.includes("Checkout active r2"), "card must show local revision");
      check(secondCard.includes("Not in checkout"), "main-only decision must be shown");
      const verifiedRoles = document.querySelectorAll(
        "#story-role-evidence .story-link.verified");
      check(verifiedRoles.length === verifiedCount,
        "role links must show mainline evidence");
    } else {
      check(stats.includes("Not run\\nVerified on release"),
        "skipped count must be unavailable");
      const summary = document.querySelector("#story-summary").innerText;
      check(summary.includes("Story verification unavailable"),
        "skipped story must be unavailable");
      check(!document.querySelector("#story-role-evidence .story-link.verified"),
        "skipped evidence must not be green");
    }
    const filter = document.querySelector("#status-filter");
    filter.value = "complete";
    filter.dispatchEvent(new Event("change", { bubbles: true }));
    check(Boolean(document.querySelector("#auth-rbac-D-01")) === firstVerified,
      "verified filter must follow mainline evidence");
    check(Boolean(document.querySelector("#auth-rbac-D-02")) === !skipped,
      "verified filter must include main-only decisions");
    check(!document.querySelector("#auth-rbac-D-99"),
      "verified filter must exclude local-only decisions");
    const search = document.querySelector("#search");
    search.value = "no matching decision";
    search.dispatchEvent(new Event("input", { bubbles: true }));
    first.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    check(search.value === "" && filter.value === "",
      "graph navigation must clear filters");
    check(Boolean(document.querySelector("#auth-rbac-D-01")),
      "graph navigation must restore its target");
    check(location.hash === "#auth-rbac-D-01",
      "graph navigation must select its target");
    const story = document.querySelector(".story").getBoundingClientRect();
    check(story.left >= 0 && story.right <= document.documentElement.clientWidth,
      "story must fit the viewport");
  } catch (error) {
    failures.push(String(error.stack || error));
  }
  const report = document.createElement("pre");
  report.id = "browser-test-result";
  report.textContent = JSON.stringify(failures);
  document.body.append(report);
})();
</script>
"""
    checks = (
        checks.replace("SKIPPED", json.dumps(skipped))
        .replace("FIRST_VERIFIED", json.dumps(not skipped and evidence == "verified"))
        .replace("VERIFIED_COUNT", str(verified_count))
    )
    page_path = tmp_path / "dashboard.html"
    page_path.write_text(page.replace("</body>", checks + "</body>"), encoding="utf-8")
    result = subprocess.run(
        [
            chrome_executable(),
            "--headless",
            "--disable-gpu",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-sync",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-size=375,800",
            f"--user-data-dir={tmp_path / 'chrome-profile'}",
            "--dump-dom",
            page_path.as_uri(),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    match = re.search(
        r'<pre id="browser-test-result">(.*?)</pre>', result.stdout, re.DOTALL
    )
    assert match, f"Browser did not finish dashboard checks: {result.stderr}"
    assert json.loads(html.unescape(match.group(1))) == []
