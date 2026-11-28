"""Pre-commit check: blocks commits that touch files outside the current branch's owned paths.

Installed once per clone with:  git config core.hooksPath .githooks
"""
import os
import subprocess
import sys

SHARED = "shared files belong to the integrator (main)"

OWNED = {
    "p1-voice": ["voice/", "web/src/voice/", "docs/latency.md"],
    "p2-engine": ["contracts/", "cases/", "personas/", "engine/"],
    "p3-eval": ["db/", "eval/", "grader/", "fixtures/", "llm.py", "docs/eval.md"],
    "p4-web": ["web/", "docs/testing.md", "README.md"],
    "p5-avatar": ["web/src/avatar/"],
}
# Paths that p4-web may NOT touch even though they are under web/
EXCLUDED = {
    "p4-web": ["web/src/voice/", "web/src/avatar/", "web/package.json", "web/package-lock.json", "web/pnpm-lock.yaml"],
}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def main() -> int:
    # Finishing a merge (e.g. `git merge main` with conflicts) brings in other people's
    # files on purpose, so it is allowed.
    merge_head = git("rev-parse", "--git-path", "MERGE_HEAD")
    if os.path.exists(merge_head):
        return 0
    branch = git("branch", "--show-current")
    if branch == "main":
        return 0  # integrator
    if branch not in OWNED:
        print(f"[ownership] Branch '{branch}' is not a known role branch "
              f"({', '.join(OWNED)}). Commit blocked. Ask the integrator.")
        return 1

    files = [f for f in git("diff", "--cached", "--name-only").splitlines() if f]
    allowed = OWNED[branch]
    excluded = EXCLUDED.get(branch, [])
    bad = [
        f for f in files
        if not any(f == p or f.startswith(p) for p in allowed)
        or any(f == p or f.startswith(p) for p in excluded)
    ]
    if bad:
        print(f"[ownership] Commit blocked on '{branch}'. These files are not yours:")
        for f in bad:
            print(f"   - {f}")
        print(f"[ownership] You may only change: {', '.join(allowed)}"
              + (f" (except {', '.join(excluded)})" if excluded else ""))
        print("[ownership] Unstage them (git restore --staged <file>) and ask the owner. "
              f"Note: {SHARED}.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
