"""Install the optional Caveman skill and codebase-memory-mcp on any supported OS."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request


TOOL_ROOT = Path(__file__).resolve().parent.parent
CBM_INSTALL_PS1 = "https://raw.githubusercontent.com/DeusData/codebase-memory-mcp/main/install.ps1"
CBM_INSTALL_SH = "https://raw.githubusercontent.com/DeusData/codebase-memory-mcp/main/install.sh"
CAVEMAN_SOURCE = "juliusbrussee/caveman"


def _default_project_root() -> Path:
    """Use the host repository for a submodule, otherwise use this tool checkout."""
    parent = TOOL_ROOT.parent
    if any((parent / marker).exists() for marker in (".git", "AGENTS.md", ".agent")):
        return parent
    return TOOL_ROOT


def _cbm_candidates() -> list[Path]:
    home = Path.home()
    candidates = [
        home / ".local" / "bin" / "codebase-memory-mcp",
        home / "bin" / "codebase-memory-mcp",
        Path("/usr/local/bin/codebase-memory-mcp"),
    ]
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.insert(
            0,
            Path(local_app_data)
            / "Programs"
            / "codebase-memory-mcp"
            / "codebase-memory-mcp.exe",
        )
    return candidates


def _find_cbm() -> str | None:
    found = shutil.which("codebase-memory-mcp")
    if found:
        return found
    return next((str(path) for path in _cbm_candidates() if path.is_file()), None)


def _skill_candidates(project_root: Path) -> list[Path]:
    paths: list[Path] = []
    for root in (project_root, TOOL_ROOT, Path.home()):
        paths.extend(
            [
                root / ".claude" / "skills" / "caveman" / "SKILL.md",
                root / ".agents" / "skills" / "caveman" / "SKILL.md",
                root / ".cursor" / "skills" / "caveman" / "SKILL.md",
            ]
        )
    return paths


def _find_caveman(project_root: Path) -> Path | None:
    return next((path for path in _skill_candidates(project_root) if path.is_file()), None)


def _run(command: list[str], *, cwd: Path, dry_run: bool) -> int:
    print("+", subprocess.list2cmdline(command))
    if dry_run:
        return 0
    return subprocess.run(command, cwd=str(cwd), check=False).returncode


def _native_command(executable: str, *args: str) -> list[str]:
    if os.name == "nt" and Path(executable).suffix.lower() in {".bat", ".cmd"}:
        return [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", executable, *args]
    return [executable, *args]


def _install_cbm(*, dry_run: bool) -> bool:
    existing = _find_cbm()
    if existing:
        print(f"CBM already installed: {existing}")
        return True

    print("Installing codebase-memory-mcp from its official installer...")
    with tempfile.TemporaryDirectory(prefix="refine-prompt-cbm-") as temp_dir:
        temp = Path(temp_dir)
        if os.name == "nt":
            shell = shutil.which("pwsh") or shutil.which("powershell")
            if not shell:
                print("ERROR: PowerShell is required to install CBM on Windows.")
                return False
            installer = temp / "install.ps1"
            command = [
                shell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(installer),
            ]
            url = CBM_INSTALL_PS1
        else:
            shell = shutil.which("bash")
            if not shell:
                print("ERROR: bash is required to install CBM on Linux/macOS.")
                return False
            installer = temp / "install.sh"
            command = [shell, str(installer)]
            url = CBM_INSTALL_SH

        print(f"Download: {url}")
        if not dry_run:
            try:
                with urllib.request.urlopen(url, timeout=30) as response:
                    installer.write_bytes(response.read())
            except Exception as exc:
                print(f"ERROR: failed to download CBM installer: {exc}")
                return False
        if _run(command, cwd=temp, dry_run=dry_run) != 0:
            print("ERROR: codebase-memory-mcp installer failed.")
            return False

    if dry_run:
        return True
    installed = _find_cbm()
    if installed:
        print(f"CBM installed: {installed}")
        return True
    print("ERROR: CBM installer completed but its binary was not detected.")
    return False


def _install_caveman(project_root: Path, *, force: bool, dry_run: bool) -> bool:
    existing = _find_caveman(project_root)
    if existing and not force:
        print(f"Caveman already installed: {existing}")
        return True

    npx = shutil.which("npx")
    if not npx:
        print("ERROR: npx is required to install the Caveman skill (install Node.js first).")
        return False

    command = _native_command(
        npx,
        "-y",
        "skills",
        "add",
        CAVEMAN_SOURCE,
        "--copy",
        "-a",
        "claude-code",
        "-s",
        "caveman",
        "-y",
    )
    print(f"Installing Caveman into: {project_root}")
    if _run(command, cwd=project_root, dry_run=dry_run) != 0:
        print("ERROR: Caveman skill installer failed.")
        return False
    if dry_run:
        return True

    installed = _find_caveman(project_root)
    if not installed:
        print("ERROR: installer completed but Caveman SKILL.md was not detected.")
        return False

    global_skill = Path.home() / ".claude" / "skills" / "caveman"
    if installed.parent != global_skill and (force or not global_skill.exists()):
        global_skill.parent.mkdir(parents=True, exist_ok=True)
        if global_skill.exists():
            shutil.rmtree(global_skill)
        shutil.copytree(installed.parent, global_skill)
        installed = global_skill / "SKILL.md"
    print(f"Caveman installed: {installed}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install Caveman and codebase-memory-mcp for Refine Prompt Tool."
    )
    parser.add_argument("--force-skills", action="store_true")
    parser.add_argument("--skip-skills", action="store_true")
    parser.add_argument("--skip-cbm", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--project-root", type=Path, default=_default_project_root())
    args = parser.parse_args()

    project_root = args.project_root.expanduser().resolve()
    if not project_root.is_dir():
        print(f"ERROR: project root does not exist: {project_root}")
        return 2

    print(f"Agent stack project root: {project_root}")
    cbm_ok = True if args.skip_cbm else _install_cbm(dry_run=args.dry_run)
    skill_ok = True
    if not args.skip_skills:
        skill_ok = _install_caveman(
            project_root,
            force=args.force_skills,
            dry_run=args.dry_run,
        )

    if cbm_ok and skill_ok:
        print("Agent stack is ready." if not args.dry_run else "Agent stack dry run passed.")
        return 0
    print("Agent stack installation is incomplete.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
