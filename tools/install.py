"""安装个人版清关评审技能，注册当前用户的定时更新任务。"""

import argparse
import shutil
import sys
from pathlib import Path

import schedule
import update


def install(minutes=None):
    schedule.check_platform()
    old = update.read_json(update.CONFIG)
    if minutes is None:
        minutes = old.get("interval_minutes", schedule.DEFAULT_MINUTES)
    git = shutil.which("git")
    if not git:
        raise ValueError("请先安装 Git。")
    config = dict(interval_minutes=minutes, git=str(Path(git).absolute()), python=sys.executable)
    script = Path(update.__file__).read_bytes()
    with update.sync(config["git"]) as message, update.replace_file(schedule.SCRIPT, script):
        schedule.register(config)
    return f"{message}，已设置每 {minutes} 分钟检查一次。"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", nargs="?", default=update.SKILL, choices=[update.SKILL])
    schedule.add_interval(parser)
    args = parser.parse_args()
    sys.exit(update.run(lambda: install(args.interval)))
