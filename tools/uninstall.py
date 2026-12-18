"""取消自动更新，保留已安装的个人技能和历史日志。"""

import argparse
import sys

import schedule
import update


def uninstall():
    update.configuration()
    schedule.task_info(remove=True)
    update.CONFIG.unlink()
    schedule.SCRIPT.unlink(missing_ok=True)
    update.STATE.unlink(missing_ok=True)
    return f"已取消自动更新，保留 {update.TARGET}。"


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    sys.exit(update.run(uninstall))
