"""Build or verify the public MiniProto release. Never call the MCP service."""
import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.parse import unquote
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "dist/miniproto-openai-plugin.zip"
SKILL = "skills/miniproto-harness/SKILL.md"
ICON = "assets/icon.png"
HOST = "https://www.miniproto.com"
URL = HOST + "/api/mcp"
TOOLS = set("""search_connectors get_connector list_connector_families list_wires
get_lead_times get_capabilities validate_harness price_harness""".split())
PACKAGE = {name: name for name in (ICON, SKILL, "LICENSE")}
PACKAGE.update({".codex-plugin/plugin.json": "openai/.codex-plugin/plugin.json", ".mcp.json": "openai/.mcp.json"})
FILES = set(PACKAGE.values()) | {
    "README.md", ".gitignore", ".claude-plugin/plugin.json", ".mcp.json",
    "cursor/mcp.json", "plugin.json", "mcp_config.json", "server.json",
    "examples/sample-pinout.csv", "examples/sample-wireviz.yml", "scripts/validate.py",
}
SCHEMAS = {
    "server.json": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
    "plugin.json": "https://antigravity.google/schemas/v1/plugin.json",
}
FORBIDDEN = re.compile(
    r"\.ts[.]net|/home/[\w-]+/"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY|(?:gh[pousr]_|github_pat_|sk-|xox[baprs]-)[\w-]{12,}"
    r"|AKIA[A-Z0-9]{16}|bearer\s+[\w.-]{8,}|https?://[^\s/]+@"
    r"""|(?:password|secret|api[_-]?key|token|authorization)["']?\s*[:=]\s*["']?[\w./+-]{5,}"""
    r"|(?:customer|client)[_ -]?(?:name|id|email|address|phone)\b"
    r"|[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I,
)


def check(condition, message):
    if not condition:
        raise SystemExit("FAIL " + message)


def scan():
    found = set()
    for path in ROOT.rglob("*"):
        name = path.relative_to(ROOT).as_posix()
        if name.split("/")[0] == ".git":
            continue
        check(not path.is_symlink(), "symlink in release")
        if path.is_dir() or name == ARCHIVE:
            continue
        check(name in FILES, "unexpected file in release")
        found.add(name)
    check(found == FILES, "missing files " + str(FILES - found))
    data = {name: (ROOT / name).read_bytes() for name in FILES}
    for name, raw in data.items():
        check(raw, f"empty file {name}")
        if name == ICON:
            check(hashlib.sha256(raw).hexdigest() ==
                  "981e1a8cbc541a2163569ab82a39032da4f0b8a362f5acd2b776489e676c6fd3",
                  "unreviewed icon")
            continue
        body = unquote(raw.decode()).replace(r"\/", "/")
        body = re.sub(r"(?<![\w.+-])support@miniproto\.com(?![\w.-])", "", body)
        check(not FORBIDDEN.search(body), f"restricted content in {name}")
    print(f"PASS {len(data)} allowlisted files, 0 restricted matches")
    return data


def validate_manifest(data, schemas):
    docs = {name: json.loads(raw) for name, raw in data.items() if name.endswith(".json")}
    for name, url in SCHEMAS.items():
        check(docs[name]["$schema"] == url, f"schema URL in {name}")
        raw = (schemas / url.split("/")[-1]).read_bytes() if schemas else urlopen(url, timeout=20).read()
        if name == "server.json":
            check(hashlib.sha256(raw).hexdigest() ==
                  "3fba09590c99f61735d234822279f4223fab9e300c0a81e81c91ab62a4114de0",
                  "unexpected Registry schema revision")
        jsonschema.validate(docs[name], json.loads(raw), format_checker=jsonschema.FormatChecker())

    check(hashlib.sha256(data["server.json"]).hexdigest() ==
          "61eb4ddf1cbf9171b373323dee301c37b28287b15b296657e687154168ad44aa",
          "Registry descriptor differs from reviewed version")
    reg = docs["server.json"]
    check(reg["name"] == "com.miniproto/harness" and reg["version"] == "1.0.0"
          and reg["remotes"] == [{"type": "streamable-http", "url": URL}], "Registry identity")
    for name in (".claude-plugin/plugin.json", "plugin.json", "openai/.codex-plugin/plugin.json"):
        check(docs[name]["name"] == "miniproto" and docs[name]["version"] == reg["version"], name)
    for name, config in {
        ".mcp.json": {"type": "http", "url": URL},
        "cursor/mcp.json": {"url": URL},
        "mcp_config.json": {"serverUrl": URL},
        "openai/.mcp.json": {"url": URL,
                            "extensions": {"com.openai": {"auth": {
                                "type": "mixed",
                                "authorizationUrl": HOST + "/oauth/authorize",
                                "tokenUrl": HOST + "/oauth/token",
                                "client": {"mode": "cimd"},
                            }}}},
    }.items():
        expected = {"mcpServers": {"miniproto": config}}
        check(docs[name] == expected, name)
    link = re.search(r"https://cursor.com/install-mcp\?name=miniproto&config=([^)]+)", data["README.md"].decode())
    check(link and json.loads(base64.b64decode(unquote(link[1]), validate=True)) == {"url": URL},
          "Cursor install link")
    plugin = docs["openai/.codex-plugin/plugin.json"]
    check(plugin["skills"] == "./skills/" and plugin["mcpServers"] == "./.mcp.json", "Codex paths")
    ext = plugin["extensions"]["com.openai"]
    ui, review = plugin["interface"], ext["review"]
    for key, path in {"websiteURL": "", "supportURL": "/contact", "privacyPolicyURL": "/privacy",
                      "termsOfServiceURL": "/terms"}.items():
        check(ui[key] == HOST + path, key)
    check(ui["composerIcon"] == ui["logo"] == "./" + ICON and docs["plugin.json"]["logo"] == ICON
          and 0 < len(ui["shortDescription"]) <= 30 and 0 < len(ui["displayName"]) <= 30
          and ext["publication"]["countries"] == ["US", "CA"] and review["commerce"] is True
          and "physical goods" in review["commerce_description"].lower(), "listing fields")
    for kind, count in (("positive", 5), ("negative", 3)):
        cases = review["test_cases"][kind]
        check(len(cases) == count, "review case count")
        for case in cases:
            names = set(case["tools_triggered"].split(", ")) if case.get("tools_triggered") else set()
            check(names <= TOOLS and (names or kind == "negative") and case["expected_behavior"]
                  and case["description"] and case["prompt"], "review case")
    print(f"PASS {len(docs)} JSON files, Registry + Google schemas, 4 client configs, Cursor link, 8 review cases")


def validate_skill(data, tools):
    skill = data[SKILL].decode()
    header = yaml.safe_load(skill.split("---\n", 2)[1])
    check(header["name"] == "miniproto-harness" and header["description"], "frontmatter")
    json.loads(skill.split("```json\n")[1].split("```")[0])
    names = set(re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", skill))
    check(names == TOOLS, "skill tool set")
    if tools:
        source = tools.read_text()
        declared = re.search(r"MCP_(?:PUBLIC_)?TOOL_NAMES\s*=\s*\[(.*?)\]\s*as const", source, re.S)
        declared_names = set(re.findall(r'"(\w+)"', declared[1])) if declared else set()
        check(names <= declared_names, "server tool parity")
    print("PASS skill YAML, JSON example, 8/8 tools against " + ("TypeScript" if tools else "release list"))

    wiring = yaml.safe_load(data["examples/sample-wireviz.yml"])
    rows = list(csv.DictReader(io.StringIO(data["examples/sample-pinout.csv"].decode())))
    check(len(rows) == 3 and len(wiring["connections"]) == 1, "fixture count")
    parts, cable = wiring["connectors"], wiring["cables"]["W1"]
    a, bundle, b = wiring["connections"][0]
    for row, left, index, right in zip(rows, a["J1"], bundle["W1"], b["J2"], strict=True):
        signal = parts["J1"]["pinlabels"][left - 1]
        color = {"BK": "Black", "WH": "White", "RD": "Red"}[cable["colors"][index - 1]]
        check(signal == parts["J2"]["pinlabels"][right - 1] and list(row.values()) ==
              ["J1", parts["J1"]["mpn"], str(left), "J2", parts["J2"]["mpn"], str(right),
               signal, str(cable["length"] * 1000), cable["type"], cable["gauge"], color, "1"],
              "CSV and WireViz mismatch")
    print("PASS WireViz YAML and CSV agree on 3 conductors")


def archive(data, build):
    path = ROOT / ARCHIVE
    if build:
        path.parent.mkdir(exist_ok=True)
        with ZipFile(path, "w") as out:
            for name, src in sorted(PACKAGE.items()):
                info = ZipInfo(name)
                info.external_attr = 0o100644 << 16
                out.writestr(info, data[src], compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        check(sorted(z.namelist()) == sorted(PACKAGE) and not z.comment, "ZIP file list")
        for info in z.infolist():
            expected = data[PACKAGE[info.filename]]
            check(info.file_size == len(expected) and not info.extra and not info.comment
                  and info.external_attr >> 16 == 0o100644 and z.read(info) == expected,
                  "ZIP content or permissions")
        check(z.testzip() is None, "ZIP CRC")
    print(f"PASS ZIP {len(PACKAGE)} nonempty files, CRC and source bytes match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--schemas", type=Path)
    parser.add_argument("--tools", type=Path)
    args = parser.parse_args()
    files = scan()
    validate_manifest(files, args.schemas)
    validate_skill(files, args.tools)
    archive(files, args.build)
