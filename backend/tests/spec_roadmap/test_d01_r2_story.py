import json
import re
import subprocess

from scripts import generate_roadmap


def render_story(roadmap: dict) -> dict:
    template = generate_roadmap.TEMPLATE_PATH.read_text(encoding="utf-8")
    html = generate_roadmap.render_html(roadmap, template)
    script = re.search(r"<script>\s*(.*?)\s*</script>", html, re.DOTALL)
    assert script
    harness = """
const vm = require("node:vm");
const input = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
class Node {
  constructor(text = "") {
    this.textContent = text; this.children = []; this.style = {};
    this.dataset = {}; this.listeners = {}; this.value = "";
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  setAttribute(name, value) { this[name] = value; }
  addEventListener(name, callback) { this.listeners[name] = callback; }
  get childElementCount() { return this.children.length; }
}
const nodes = new Map();
const get = (id) => {
  if (!nodes.has(id)) nodes.set(id, new Node());
  return nodes.get(id);
};
get("roadmap-data").textContent = JSON.stringify(input.roadmap);
const document = {
  getElementById: get,
  createElement: () => new Node(),
  createElementNS: () => new Node(),
  createTextNode: (text) => new Node(text)
};
vm.runInNewContext(input.script, {document});
const serialize = (node) => ({
  text: node.textContent, href: node.href, width: node.style.width,
  className: node.className || node["class"], ariaLabel: node["aria-label"],
  children: node.children.map(serialize)
});
const firstLink = get("story-steps").children[0].children[1].children[3].children
  .find((node) => node.href);
get("search").value = "no matches";
get("status-filter").value = "blocked";
if (firstLink) firstLink.listeners.click();
const modules = serialize(get("modules"));
get("status-filter").value = "complete";
get("status-filter").listeners.change();
const verifiedFilter = serialize(get("modules"));
get("status-filter").value = "";
console.log(JSON.stringify({
  summary: serialize(get("story-summary")),
  steps: serialize(get("story-steps")),
  roleEvidence: serialize(get("story-role-evidence")),
  notice: serialize(get("mainline-notice")),
  stats: serialize(get("stats")),
  modules, verifiedFilter,
  graph: serialize(get("dependency-graph")),
  ready: serialize(get("ready-list")),
  search: get("search").value,
  filter: get("status-filter").value
}));
"""
    result = subprocess.run(
        ["node", "-e", harness],
        input=json.dumps({"roadmap": roadmap, "script": script.group(1)}),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def text_content(node: dict) -> str:
    return " ".join(
        [node["text"], *(text_content(child) for child in node["children"])]
    )


def test_story_tracks_verified_blocked_and_missing_decisions() -> None:
    roadmap = generate_roadmap.build_roadmap(ref="main", skip_tests=True)
    for module in roadmap["modules"]:
        for decision in module["decisions"]:
            decision.update(
                evidence_status="not_run", readiness="ready", open_questions=[]
            )
            if module["slug"] == "auth-rbac" and decision["id"] == "D-02":
                decision.update(evidence_status="verified", readiness="complete")
            if module["slug"] == "time-logs" and decision["id"] == "D-01":
                decision.update(readiness="blocked", open_questions=["OQ-01"])
        if module["slug"] == "auth-rbac":
            module["decisions"] = [
                decision for decision in module["decisions"] if decision["id"] != "D-01"
            ]

    result = render_story(roadmap)
    summary = text_content(result["summary"])
    steps = result["steps"]["children"]
    assert "1 of 10 story decisions verified" in summary
    assert "9 still need verified evidence" in summary
    assert result["summary"]["children"][2]["children"][0]["width"] == "10%"
    assert "Reference missing" in text_content(steps[0])
    assert "auth-rbac:D-01 · Decision missing" in text_content(steps[0])
    assert "Blocked by open question: OQ-01" in text_content(steps[1])
    assert "time-logs:D-01 · Blocked by open question · Tests not run" in text_content(
        steps[1]
    )
    assert result["search"] == result["filter"] == ""


def test_story_shows_verified_decisions_without_claiming_full_completion() -> None:
    roadmap = generate_roadmap.build_roadmap(ref="main", skip_tests=True)
    for module in roadmap["modules"]:
        for decision in module["decisions"]:
            decision.update(
                evidence_status="verified", readiness="complete", open_questions=[]
            )

    result = render_story(roadmap)
    assert "10 of 10 story decisions verified" in text_content(result["summary"])
    assert all(
        "Decisions verified" in text_content(step)
        for step in result["steps"]["children"]
    )
    assert result["summary"]["children"][2]["children"][0]["width"] == "100%"
    template = generate_roadmap.TEMPLATE_PATH.read_text(encoding="utf-8")
    assert "not features or end-to-end testing" in template
