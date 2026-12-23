#!/usr/bin/env python3
"""Generate Phase 6 source-based feature/API inventories against the preserved Phase 5 source."""
from __future__ import annotations

import ast
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "YesPlayMusic-src" / "YesPlayMusic-master"
ARCHIVE = ROOT / "release/phase5/source/Aria-0.4.10-phase5-r3-build-source.zip"
REPORTS = ROOT / "release/phase6/reports"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def archive_files(z: zipfile.ZipFile, suffix: str) -> dict[str, bytes]:
    return {name: z.read(name) for name in z.namelist() if name.endswith(suffix)}


def vue_inventory(files: dict[str, bytes], root: str) -> dict[str, dict[str, object]]:
    output = {}
    for name, content in files.items():
        if f"/{root}/" not in name or not name.endswith(".vue"):
            continue
        text = content.decode("utf-8", errors="replace")
        events = re.findall(r"@([\w:-]+)\s*=\s*['\"]([^'\"]+)['\"]", text)
        buttons = len(re.findall(r"<button\b", text, re.I))
        output[name.split(f"/{root}/", 1)[1]] = {
            "buttons": buttons,
            "events": sorted({f"@{event} → {handler.strip()}" for event, handler in events}),
        }
    return output


def flask_routes(source: bytes) -> list[str]:
    try:
        tree = ast.parse(source.decode("utf-8-sig", errors="replace"))
    except SyntaxError:
        return []
    routes = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                continue
            if decorator.func.attr != "route":
                continue
            path = next((arg.value for arg in decorator.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)), "?")
            methods = next((kw.value for kw in decorator.keywords if kw.arg == "methods"), None)
            verbs = sorted(item.value for item in methods.elts if isinstance(item, ast.Constant)) if isinstance(methods, (ast.List, ast.Tuple)) else ["GET"]
            routes.append(f"{','.join(verbs)} `{path}` → `{node.name}`")
    return sorted(set(routes))


def node_api(files: dict[str, bytes]) -> list[str]:
    routes = set()
    for name, content in files.items():
        if "/src/api/" not in name or not name.endswith(".js"):
            continue
        text = content.decode("utf-8", errors="replace")
        for match in re.finditer(r"(requestJson|request|axios\.(?:get|post|put|delete))\s*\(\s*(['\"`])([^'\"`]+)", text):
            routes.add(f"`{match.group(3)}` ({name.rsplit('/', 1)[-1]})")
    return sorted(routes)


def ipc_channels(files: dict[str, bytes]) -> list[str]:
    channels = set()
    for name, content in files.items():
        if "/src/electron/" not in name or not name.endswith(".js"):
            continue
        text = content.decode("utf-8", errors="replace")
        for match in re.finditer(r"\bbridge\.(on|handle)\(\s*['\"]([^'\"]+)['\"]", text):
            channels.add(f"`{match.group(2)}` ({match.group(1)})")
    return sorted(channels)


def backend_routes(files: dict[str, bytes], root: str) -> list[str]:
    key = next((name for name in files if name.endswith(f"{root}/main.py")), None)
    return flask_routes(files[key]) if key else []


def list_block(title: str, items: list[str]) -> list[str]:
    if not items:
        return [f"### {title}", "", "- 未检出；不代表功能不存在，请人工复核动态注册。", ""]
    return [f"### {title}（{len(items)} 项）", "", *[f"- {item}" for item in items], ""]


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as z:
        old_views = vue_inventory(archive_files(z, ".vue"), "src/views")
        all_old = {name: z.read(name) for name in z.namelist()}
        old_nodes = node_api(all_old)
        old_ipc = ipc_channels(all_old)
        old_py = backend_routes(all_old, "Netease_url-main")
        old_pkg = next(z.read(name) for name in z.namelist() if name.endswith("/YesPlayMusic-master/package.json"))
    workspace = ROOT
    scan_roots = [APP / "src", workspace / "Netease_url-main"]
    current_files = {"/" + str(p.relative_to(workspace)).replace("\\", "/"): p.read_bytes()
                     for root in scan_roots for p in root.rglob("*") if p.is_file()}
    current_views = {p.relative_to(APP / "src/views").as_posix(): p.read_bytes() for p in (APP / "src/views").rglob("*.vue")}
    old_pkg_data = __import__("json").loads(old_pkg)
    current_pkg_data = __import__("json").loads((APP / "package.json").read_text(encoding="utf-8"))
    old_view_names = sorted(old_views)
    current_view_names = sorted(current_views)
    button_count = sum(int(item["buttons"]) for item in old_views.values())
    click_count = sum(sum(event.startswith("@click ") for event in item["events"]) for item in old_views.values())
    report = [
        "# Aria Phase 6 — Original Feature Inventory", "",
        "> Static source inventory only. It does not assert runtime behavior or feature parity. Every listed behavior still requires a packaged-app test and evidence.", "",
        "## Identity and provenance", "",
        f"- Original Windows installation observed in Phase 5: Aria {old_pkg_data.get('version', 'unknown')}; installed executable SHA-256 `5CCFA045673444EA369BDF362740D51A5D4535133DE8E4A5BAE88FE606E7532F`.",
        f"- Preserved source snapshot: `{ARCHIVE.relative_to(ROOT).as_posix()}`, SHA-256 `{digest(ARCHIVE)}`; package version `{old_pkg_data.get('version', 'unknown')}`.",
        f"- Current source package: `{current_pkg_data.get('name')}@{current_pkg_data.get('version')}`; directory `{APP.relative_to(ROOT).as_posix()}`.",
        "- The host installation was not launched or modified during inventory generation. Historical source and binary provenance are distinct; this ZIP is the preserved Phase 5 build input, not a claim that it is the exact source used to build the host-installed executable.",
        "- Evidence level: source-confirmed only. This is not a complete observed runtime inventory; Linux and Windows end-to-end equivalence remains NOT RUN/BLOCKED as detailed in `TEST_RESULTS.json`.", "",
        "## Original user-facing surface", "",
        f"- Views in preserved source: {len(old_views)}; Vue `<button>` elements found in those files: {button_count}; literal `@click` bindings: {click_count} (counts are source tokens, not unique user workflows).",
        f"- View filename comparison: original-only `{', '.join(sorted(set(old_view_names)-set(current_view_names)) ) or 'none'}`; current-only `{', '.join(sorted(set(current_view_names)-set(old_view_names)) ) or 'none'}`.",
        "- Component event bindings, menus, keyboard handlers, and dynamically rendered actions are not exhaustively converted into independent tests by this inventory.", "",
        *list_block("Original view/page files", old_view_names),
        *list_block("Node-facing frontend API URL literals", old_nodes),
        *list_block("DesktopBridge IPC channels", old_ipc),
        *list_block("Bundled Python HTTP routes", old_py),
        "## Required real-behavior verification", "",
        "- QR login, account recovery, download formats/metadata, provider authorization and selected quality need an authorized test account and packaged-app run; fixtures/health checks are not parity evidence.",
        "- User configuration, IndexedDB caches, download history, playlists and playback state require isolated source-version fixtures plus restart/rollback tests.",
        "- This report intentionally does not infer that a feature works merely because a route, view, button, or API call exists.", "",
    ]
    (REPORTS / "ORIGINAL_FEATURE_INVENTORY.md").write_text("\n".join(report), encoding="utf-8")

    current_all = current_files
    current_nodes = node_api(current_all)
    current_ipc = ipc_channels(current_all)
    current_py = backend_routes(current_all, "Netease_url-main")
    compare = [
        "# Aria Phase 6 — Backend API Comparison", "",
        f"- Baseline: Phase 5 r3 preserved build-source archive SHA-256 `{digest(ARCHIVE)}`.",
        f"- Candidate tree: `{APP.relative_to(ROOT).as_posix()}`; current git HEAD must be read from the actual tree at report regeneration time.",
        "- Method: literal frontend API URL and bridge-channel scans; Python route decorators parsed from source. Dynamic routes, URL composition, generated SDK behavior, request/response structures, authentication outcomes, and business results need manual/runtime verification.",
        "- Scope warning: this inventory is not source-to-source API parity proof and does not exercise either version.", "",
        "## Frontend URL literal delta", "",
        f"- Preserved baseline: {len(old_nodes)} distinct extracted entries; current tree: {len(current_nodes)}.",
        *list_block("Baseline entries not found by the same scanner in current tree", sorted(set(old_nodes)-set(current_nodes))),
        *list_block("Current entries not found by the same scanner in baseline", sorted(set(current_nodes)-set(old_nodes))),
        "## Python route delta", "",
        f"- Preserved baseline decorators: {len(old_py)}; current decorators: {len(current_py)}.",
        *list_block("Baseline routes not found in current tree", sorted(set(old_py)-set(current_py))),
        *list_block("Current routes not found in baseline", sorted(set(current_py)-set(old_py))),
        "## Desktop bridge channel delta", "",
        f"- Preserved baseline channels: {len(old_ipc)}; current channels: {len(current_ipc)}.",
        *list_block("Baseline channels not found in current tree", sorted(set(old_ipc)-set(current_ipc))),
        *list_block("Current channels not found in baseline", sorted(set(current_ipc)-set(old_ipc))),
        "## Runtime contract checks still required", "",
        "- Compare HTTP verbs, query/body schema, headers/cookies, return shape, status/error codes, timeout/retry semantics, and account-state propagation for every workflow.",
        "- Test packaged Electron IPC sender validation and Python/Node credential isolation with positive and negative cases.",
        "- Feature-parity gate remains blocked until login, authorized quality selection, complete download/file validation, library, playlists and settings are tested in both target OS paths.", "",
    ]
    (REPORTS / "BACKEND_API_COMPARISON.md").write_text("\n".join(compare), encoding="utf-8")


if __name__ == "__main__":
    main()

