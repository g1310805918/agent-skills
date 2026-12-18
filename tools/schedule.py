"""单独修改本机自动更新间隔，无需访问 GitHub 或重新安装技能。"""

import argparse
import os
import plistlib
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

import update

DEFAULT_MINUTES = 60
LABEL = "com.g1310805918.agent-skills.update"
PLIST = update.HOME / "Library/LaunchAgents" / (LABEL + ".plist")
SCRIPT = update.ROOT / "update.py"


def interval(text):
    match = re.fullmatch(r"([0-9]+)([mhd]?)", text.lower())
    if match:
        minutes = int(match[1]) * {"": 1, "m": 1, "h": 60, "d": 1440}[match[2]]
        if 1 <= minutes <= 31 * 1440:
            return minutes
    raise argparse.ArgumentTypeError("间隔须为 1 分钟到 31 天的正整数时长，例如 30m、2h、1d。")


def add_interval(parser, required=False):
    parser.add_argument("--interval", type=interval, required=required, metavar="时长",
                        help="例如 30m、2h、1d，纯数字按分钟计。首次安装默认 60 分钟，重装沿用原值。")


def command(*args, check=True):
    result = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    if check and result.returncode:
        detail = result.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"{args[0]} {args[1]} 操作失败（{result.returncode}）{detail}")
    return result


def mac_register(config, reinstall):
    domain = f"gui/{os.getuid()}"
    target = f"{domain}/{LABEL}"
    loaded = command("launchctl", "print", target, check=False).returncode == 0
    if not reinstall and (loaded or PLIST.exists()):
        raise ValueError(f"存在同名任务，请先核对 {PLIST}")
    data = plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [config["python"], "-I", str(SCRIPT)],
        "StartInterval": config["interval_minutes"] * 60,
        "ProcessType": "Background",
    })
    if loaded:
        if not PLIST.is_file():
            raise ValueError(f"找不到原任务配置 {PLIST}")
        command("launchctl", "bootout", target)
    try:
        with update.replace_file(PLIST, data):
            command("launchctl", "bootstrap", domain, str(PLIST))
    except BaseException:
        if loaded:
            command("launchctl", "bootstrap", domain, str(PLIST))
        raise


def windows_identity():
    # SID 在一台电脑的不同用户之间唯一，任务仅在该用户登录时运行。
    output = command("whoami.exe", "/user", "/fo", "csv", "/nh").stdout
    match = re.search(rb"S-1-\d+(?:-\d+)+", output)
    if not match:
        raise ValueError("无法获取当前 Windows 用户 SID。")
    sid = match[0].decode("ascii")
    return sid, f"AgentSkills-AutoUpdate-{sid}"


def windows_xml(config, sid):
    minutes = config["interval_minutes"]
    task = ET.Element("Task", version="1.2", xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task")
    trigger = ET.SubElement(ET.SubElement(task, "Triggers"), "TimeTrigger")
    ET.SubElement(ET.SubElement(trigger, "Repetition"), "Interval").text = f"PT{minutes}M"
    start = datetime.now() + timedelta(minutes=minutes)
    ET.SubElement(trigger, "StartBoundary").text = start.isoformat(timespec="seconds")
    principal = ET.SubElement(ET.SubElement(task, "Principals"), "Principal", id="User")
    ET.SubElement(principal, "UserId").text = sid
    ET.SubElement(principal, "LogonType").text = "InteractiveToken"
    settings = ET.SubElement(task, "Settings")
    ET.SubElement(settings, "DisallowStartIfOnBatteries").text = "false"
    ET.SubElement(settings, "StopIfGoingOnBatteries").text = "false"
    ET.SubElement(settings, "StartWhenAvailable").text = "true"
    action = ET.SubElement(ET.SubElement(task, "Actions", Context="User"), "Exec")
    ET.SubElement(action, "Command").text = config["python"]
    ET.SubElement(action, "Arguments").text = f'-I "{SCRIPT}"'
    return ET.tostring(task, xml_declaration=True, encoding="utf-16")


def windows_register(config, reinstall):
    sid, name = windows_identity()
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "task.xml"
        xml.write_bytes(windows_xml(config, sid))
        flags = ["/F"] if reinstall else []
        command("schtasks.exe", "/Create", "/TN", name, "/XML", str(xml), *flags)


def check_platform():
    if sys.platform not in ("darwin", "win32"):
        raise ValueError("自动更新支持 macOS 和原生 Windows。")


def register(config):
    check_platform()
    minutes = config["interval_minutes"]
    if type(minutes) is not int or not 1 <= minutes <= 31 * 1440:
        raise ValueError("无效的检查间隔，请用 --interval 指定 1 分钟到 31 天的间隔。")
    reinstall = update.CONFIG.exists()
    with update.replace_file(update.CONFIG, update.encode(config)):
        if sys.platform == "darwin":
            mac_register(config, reinstall)
        else:
            windows_register(config, reinstall)


def task_info(remove=False):
    check_platform()
    if sys.platform == "darwin":
        target = f"gui/{os.getuid()}/{LABEL}"
        loaded = command("launchctl", "print", target, check=False).returncode == 0
        if remove:
            if loaded:
                command("launchctl", "bootout", target)
            PLIST.unlink(missing_ok=True)
        return LABEL, loaded
    _, name = windows_identity()
    if remove:
        command("schtasks.exe", "/Delete", "/TN", name, "/F")
        return name, False
    return name, command("schtasks.exe", "/Query", "/TN", name, check=False).returncode == 0


def change(minutes):
    config = update.configuration()
    if not SCRIPT.is_file() or not Path(config["python"]).is_file():
        raise ValueError("更新脚本或 Python 不可用，请重新运行 install.py。")
    register(dict(config, interval_minutes=minutes))
    return f"自动更新间隔已改为 {minutes} 分钟。"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_interval(parser, required=True)
    args = parser.parse_args()
    sys.exit(update.run(lambda: change(args.interval)))
