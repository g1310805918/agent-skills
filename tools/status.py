"""查看个人技能、计划间隔和最近一次同步结果。"""

import argparse
from collections import deque

import schedule
import update


def status():
    config = update.configuration()
    name, found = schedule.task_info()
    state = update.read_json(update.STATE)
    print(f"定时任务　{name}（{'已注册' if found else '未找到或无权查询'}）")
    print(f"设置间隔　{config['interval_minutes']} 分钟")
    print(f"技能目录　{update.TARGET}")
    print(f"上次成功检查　{state.get('checked', '暂无')}")
    print(f"同步版本　{state.get('commit', '暂无')}")
    print(f"运行日志　{update.LOG}")
    if update.LOG.exists():
        with update.LOG.open(encoding="utf-8") as stream:
            for line in deque(stream, maxlen=5):
                print(line.rstrip())
    return 0 if found else 1


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        raise SystemExit(status())
    except (ValueError, KeyError, RuntimeError, OSError) as exc:
        raise SystemExit(str(exc))
