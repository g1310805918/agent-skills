"""Resolve the review to immutable commits without changing the repository."""

import argparse
import json
import subprocess
from pathlib import Path


def git(*args, missing_ok=False):
    result = subprocess.run(["git", *args], text=True, capture_output=True)
    if missing_ok and result.returncode == 1:
        return None
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} 失败")
    return result.stdout.rstrip("\n")


def resolve(name, namespaces):
    for namespace in namespaces:
        prefix = f"refs/{namespace}/"
        if name.startswith("refs/") and not name.startswith(prefix):
            continue
        ref = name if name.startswith(prefix) else prefix + name
        if git("check-ref-format", ref, missing_ok=True) is None:
            raise ValueError(f"引用名无效 {name!r}")
        # Exact ref lookup only. Never interpret a revision expression as a name.
        if git("show-ref", "--verify", "--quiet", ref, missing_ok=True) is not None:
            oid = git("show-ref", "--verify", "--hash", ref)
            return ref, git("rev-parse", "--verify", oid + "^{commit}")
    return None


def review_scope(args):
    root = Path(git("rev-parse", "--show-toplevel"))
    if len(args.refs) == 2:
        mode = "tags"
        namespaces = ["tags"]
        if args.allow_branches:
            namespaces += ["heads", "remotes"]
        start, end = (resolve(name, namespaces) for name in args.refs)
        if not start or not end:
            missing = args.refs[0] if not start else args.refs[1]
            raise ValueError(f"找不到指定的发布引用 {missing}，默认只接受 Tag")
        label = "-to-".join(args.refs)
    else:
        mode = "branch"
        if args.refs:
            start = resolve(args.refs[0], ["heads", "tags", "remotes"])
        else:
            start = resolve("master", ["heads"]) or resolve("main", ["heads"])
        if not start:
            raise ValueError(f"找不到基准 {args.refs[0] if args.refs else 'master 或 main'}")
        branch = git("symbolic-ref", "--quiet", "HEAD", missing_ok=True) or ""
        head = git("rev-parse", "--verify", "HEAD^{commit}")
        end = branch or "HEAD", head
        label = branch.removeprefix("refs/heads/") or f"HEAD-{head[:12]}"

    bases = (git("merge-base", "--all", start[1], end[1], missing_ok=True) or "").splitlines()
    three_dot = args.three_dot or (mode == "branch" and not args.two_dot)
    if three_dot and len(bases) != 1:
        raise ValueError("没有唯一共同祖先，需明确比较起点或要求直接比较两个快照")
    left = bases[0] if three_dot else start[1]
    paths = ["."] if args.include_tests else [".", ":(exclude,glob)**/src/test/**"]
    stat = git("-C", str(root), "diff", "--no-ext-diff", "--no-textconv",
               "--find-renames", "--shortstat", left, end[1], "--", *paths)
    return {
        "root": str(root), "mode": mode, "label": label,
        "base_ref": start[0], "base": start[1], "target_ref": end[0], "target": end[1],
        "merge_bases": bases, "comparison": "..." if three_dot else "..",
        "left": left, "paths": paths, "stat": stat.strip() or "0 files changed",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument("--two-dot", action="store_true", help="直接比较快照")
    comparison.add_argument("--three-dot", action="store_true", help="从唯一共同祖先比较")
    parser.add_argument("--include-tests", action="store_true")
    parser.add_argument("--allow-branches", action="store_true", help="双参数允许分支代替缺失的 Tag")
    parser.add_argument("refs", nargs="*", metavar="REF")
    options = parser.parse_args()
    if len(options.refs) > 2 or (options.allow_branches and len(options.refs) != 2):
        parser.error("需要零至两个引用，--allow-branches 仅用于双参数")
    try:
        print(json.dumps(review_scope(options), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))
