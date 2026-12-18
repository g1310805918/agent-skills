"""同步个人技能。定时任务只运行安装时保存的本脚本，不执行下载的代码。"""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

SKILL = "clearance-code-review"
REMOTE = "https://github.com/g1310805918/agent-skills.git"
HOME = Path.home()
ROOT = HOME / ".agent-skills" / SKILL
TARGET = HOME / ".agents" / "skills" / SKILL
CONFIG = ROOT / "config.json"
STATE = ROOT / "state.json"
LOG = ROOT / "update.log"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def configuration():
    config = read_json(CONFIG)
    if not config:
        raise ValueError("尚未安装自动更新，请先运行 tools/install.py。")
    return config


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        fresh = Path(tmp) / "new"
        fresh.write_bytes(payload)
        fresh.replace(path)


@contextmanager
def replace_file(path, payload):
    """后续步骤失败时恢复本次写入前的内容。"""
    old = path.read_bytes() if path.exists() else None
    if payload != old:
        write(path, payload)
    try:
        yield
    except BaseException:
        if payload != old:
            if old is None:
                path.unlink(missing_ok=True)
            else:
                write(path, old)
        raise


@contextmanager
def locked():
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "update.lock").open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("无法取得更新锁，请检查是否已有任务在运行。") from exc
        yield


def run(action):
    try:
        with locked():
            message = action()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        message = f"失败，{exc}"
        code = 1
    else:
        code = 0
    line = f"{datetime.now().astimezone().isoformat(timespec='seconds')}  {message}"
    try:
        with LOG.open("a", encoding="utf-8") as stream:
            print(line, file=stream)
    except OSError as exc:
        print(f"无法记录日志，{exc}", file=sys.stderr)
    print(line, file=sys.stderr if code else sys.stdout)
    return code


def digest(directory):
    """同时核对路径和内容，拒绝链接，包括 Windows 目录联接。"""
    result = hashlib.sha256()
    pending = [directory]
    while pending:
        item = pending.pop()
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"不自动更新链接或联接目录，请检查 {item}")
        if stat.S_ISDIR(info.st_mode):
            pending.extend(sorted(item.iterdir(), reverse=True))
        elif stat.S_ISREG(info.st_mode):
            result.update(item.relative_to(directory).as_posix().encode() + b"\0")
            result.update(hashlib.sha256(item.read_bytes()).digest())
        else:
            raise ValueError(f"不支持的文件类型 {item}")
    return result.hexdigest()


def validate(directory):
    entry = (directory / "SKILL.md").read_text(encoding="utf-8")
    header = entry.split("---", 2)
    if len(header) != 3 or not re.search(rf"^name: *{SKILL} *$", header[1], re.M):
        raise ValueError("技能名称与安装目录不匹配。")
    # 仅接受本仓库已核对的策略，遇到新的 YAML 结构时保留旧版，避免误开自动调用。
    policy = (directory / "agents/openai.yaml").read_text(encoding="utf-8")
    if not re.fullmatch(r"policy: *\n +allow_implicit_invocation: +false\s*", policy):
        raise ValueError("无法确认仅手动调用策略，请核对 agents/openai.yaml。")
    for name in ("scripts/scope.py", "scripts/report.py", "rules/alibaba.md", "rules/dhl.md",
                 "rules/local.md", "references/report.md", "references/verification.md"):
        if not (directory / name).is_file():
            raise ValueError(f"技能缺少 {name}")


def git(executable, *args, cwd):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(key, None)
    result = subprocess.run([executable, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(f"Git 操作失败（退出码 {result.returncode}），请检查网络和仓库访问权限。")
    return result.stdout.decode().strip()


@contextmanager
def sync(executable):
    """注册任务与发布技能共用一次事务，注册失败时一并撤销。"""
    state = read_json(STATE)
    current = digest(TARGET) if os.path.lexists(TARGET) else None
    if state and current != state["digest"]:
        raise ValueError(f"个人副本已改动或丢失，已停止覆盖，请检查 {TARGET}")
    remote = git(executable, "ls-remote", "--exit-code", REMOTE, "refs/heads/main", cwd=ROOT)
    if not re.fullmatch(r"[0-9a-f]{40,64}\s+refs/heads/main", remote):
        raise ValueError("未取得 main 的提交号。")
    commit = remote.split()[0]
    checked = datetime.now().astimezone().isoformat(timespec="seconds")
    if state.get("commit") == commit:
        with replace_file(STATE, encode(dict(state, checked=checked))):
            yield f"已是最新版本 {commit[:10]}"
        return

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        repo = Path(tmp) / "repo"
        git(executable, "-c", "core.autocrlf=false", "clone", "--quiet", "--depth=1",
            "--branch", "main", "--single-branch", REMOTE, str(repo), cwd=ROOT)
        if git(executable, "rev-parse", "HEAD", cwd=repo) != commit:
            raise ValueError("同步期间 main 已更新，稍后重试。")
        source = repo / SKILL
        wanted = digest(source)
        validate(source)
        if current is not None and not state and current != wanted:
            raise ValueError(f"已有不同的个人副本，请先备份并移出 {TARGET}。")
        new_state = dict(commit=commit, digest=wanted, checked=checked)
        if current == wanted:
            with replace_file(STATE, encode(new_state)):
                yield f"技能内容一致 {commit[:10]}"
            return
        # 备份放在扫描目录之外，且与目标同一文件系统。
        with tempfile.TemporaryDirectory(dir=TARGET.parent.parent) as staging:
            fresh = Path(staging) / "new"
            shutil.copytree(source, fresh)
            if digest(fresh) != wanted:
                raise ValueError("复制校验失败。")
            # 恢复旧目录若受文件占用等因素阻碍，也不能随临时目录一并清理。
            backup = TARGET.parent.parent / (".previous-" + SKILL)
            if os.path.lexists(backup):
                raise ValueError(f"发现上次更新遗留的备份，请先检查 {backup}")
            if current is not None:
                if digest(TARGET) != current:
                    raise ValueError("同步期间个人副本已修改。")
                TARGET.rename(backup)
            elif os.path.lexists(TARGET):
                raise ValueError("同步期间出现新的个人副本，已停止覆盖。")
            try:
                fresh.rename(TARGET)
                with replace_file(STATE, encode(new_state)):
                    yield f"已同步 {SKILL} 到 {commit[:10]}"
            except BaseException:
                if not fresh.exists():
                    TARGET.rename(fresh)
                if current is not None:
                    backup.rename(TARGET)
                raise
            if current is not None:
                shutil.rmtree(backup)


def update():
    with sync(configuration()["git"]) as message:
        return message


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    sys.exit(run(update))
