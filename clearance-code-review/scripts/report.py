"""Publish a review draft and one shared issue list to the target Git repository."""

import argparse
import hashlib
import html
import json
import math
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

LEVELS = {
    "阻断": ("🔴", "高危（HIGH）"),
    "警告": ("🟡", "中危（MEDIUM）"),
    "提示": ("🟢", "低危（LOW）"),
    "待定": ("⚪", "低危（LOW）"),
}
FIELDS = ("level", "dimension", "title", "file", "location", "module", "author",
          "commit", "rule", "evidence", "fix")
HEADERS = ("问题编号", "严重级别", "维度", "问题标题", "文件", "方法与行号",
           "提交定位（git blame）", "负责人", "反馈状态", "反馈说明")
WIDTHS = (14, 15, 18, 80, 50, 52, 43, 12, 14, 68)


def numbered_issues(data):
    if not isinstance(data, list):
        raise ValueError("issues.json 应为数组")
    for index, issue in enumerate(data, 1):
        if not isinstance(issue, dict):
            raise ValueError(f"问题 {index} 应为对象")
        for key in FIELDS:
            if not isinstance(issue.get(key), str) or not issue[key].strip():
                raise ValueError(f"问题 {index} 缺少有效的 {key}")
        if issue["level"] not in LEVELS:
            raise ValueError(f"问题 {index} 级别无效")
    ordered = sorted(data, key=lambda row: list(LEVELS).index(row["level"]))
    return [dict(issue, id=f"ISSUE-{i:02d}") for i, issue in enumerate(ordered, 1)]


def table(issues):
    rows = ["| 编号 | 标题 | 位置 | 模块 | 作者 | 规范 | 问题与依据 | 建议 |",
            "|---|---|---|---|---|---|---|---|"]
    for issue in issues:
        icon = LEVELS[issue["level"]][0]
        fields = (issue["title"], issue["file"] + " · " + issue["location"],
                  issue["module"], issue["author"], issue["rule"], issue["evidence"], issue["fix"])
        cells = [html.escape(s, quote=False).replace("|", "&#124;").replace("\n", "<br>")
                 for s in fields]
        number = f'<span style="white-space:nowrap">{icon}&nbsp;{issue["id"]}</span>'
        rows.append("| " + " | ".join([number, *cells]) + " |")
    return "\n".join(rows)


def render(draft, issues):
    counts = Counter(issue["level"] for issue in issues)
    high, medium = counts["阻断"], counts["警告"]
    low = counts["提示"] + counts["待定"]
    verdict = "不通过" if high else "有条件通过" if medium else "通过"
    parts = {
        "{{BLOCKERS}}": (f"### 🔴 发现 {high} 项阻断性问题\n\n" + table(issues[:high])
                         if high else "未发现已核实的阻断项。"),
        "{{FINDINGS}}": table(issues[high:]) if medium + low else "无非阻断问题。",
        "{{SUMMARY}}": f"**结论**　{verdict}（阻断 {high}，警告 {medium}，提示 {low}）",
    }
    for marker in parts:
        if draft.count(marker) != 1:
            raise ValueError(f"报告草稿必须包含且仅包含一个 {marker}")
    return re.sub(r"{{(?:BLOCKERS|FINDINGS|SUMMARY)}}", lambda m: parts[m[0]], draft)


def workbook(issues):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.datavalidation import DataValidation

    book = Workbook()
    sheet = book.active
    sheet.title = "问题清单"
    sheet.append(HEADERS)
    for issue in issues:
        sheet.append([issue["id"], LEVELS[issue["level"]][1], issue["dimension"],
                      issue["title"], issue["file"], issue["location"], issue["commit"],
                      issue["author"], "待反馈", None])
    edge = Side(style="thin")
    border = Border(left=edge, right=edge, top=edge, bottom=edge)
    for column, width in zip(sheet[1], WIDTHS):
        sheet.column_dimensions[column.column_letter].width = width
    for row in sheet.rows:
        header = row[0].row == 1
        lines = 1
        for cell, width in zip(row, WIDTHS):
            if cell.value is not None:
                # Treat repository text as plain text, even when it starts with "=".
                cell.data_type = "s"
                lines = max(lines, sum(max(1, math.ceil(len(s) * 1.6 / width))
                                       for s in cell.value.split("\n")))
            cell.border = border
            cell.font = Font(size=10, bold=header)
            cell.alignment = Alignment(horizontal="center" if header else "left",
                                       vertical="center", wrap_text=True)
            if header:
                cell.fill = PatternFill("solid", fgColor="FFFFC000")
        sheet.row_dimensions[row[0].row].height = 30 if header else min(75, max(30, lines * 15))
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = f"A1:J{sheet.max_row}"
    if issues:
        status = DataValidation(type="list", formula1='"待反馈,已修复,接受风险,误报"',
                                allow_blank=True, showErrorMessage=True)
        status.error = "请从下拉列表选择反馈状态"
        sheet.add_data_validation(status)
        status.add(f"I2:I{sheet.max_row}")
    return book


def filename_label(label):
    clean = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", label).strip(" .")
    if not clean:
        raise ValueError("文件名缺少有效分支或 Tag")
    if len(clean.encode()) > 180:
        suffix = hashlib.sha256(label.encode()).hexdigest()[:12]
        clean = clean.encode()[:160].decode(errors="ignore") + "-" + suffix
    return clean


def publish(work):
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).rstrip("\n"))
    scope = json.loads((work / "scope.json").read_text(encoding="utf-8"))
    if Path(scope["root"]).resolve() != root.resolve():
        raise ValueError("当前仓库与 scope.json 不一致")
    issues = numbered_issues(json.loads((work / "issues.json").read_text(encoding="utf-8")))
    report = render((work / "report.md").read_text(encoding="utf-8"), issues)
    prefix = "code-review-" + filename_label(scope["label"]) + "-V"
    directory = root
    for part in ("code-review", date.today().isoformat()):
        directory /= part
        if directory.is_symlink():
            raise ValueError(f"报告目录不能是符号链接 {directory}")
        directory.mkdir(exist_ok=True)
    pattern = re.compile(re.escape(prefix) + r"(\d+)\.(?:md|xlsx)")
    versions = [int(m[1]) for f in directory.iterdir() if (m := pattern.fullmatch(f.name))]
    stem = prefix + str(max(versions, default=0) + 1)
    markdown, excel = directory / (stem + ".md"), directory / (stem + ".xlsx")
    with markdown.open("x", encoding="utf-8") as output:
        output.write(report)
    print(markdown)
    try:
        book = workbook(issues)
        with excel.open("xb") as output:
            try:
                book.save(output)
            except Exception:
                excel.unlink()
                raise
    except (ImportError, OSError, ValueError) as error:
        print(f"Markdown 已生成，Excel 未生成（{error}）", file=sys.stderr)
        return 2
    print(excel)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="含 scope.json、report.md、issues.json 的临时目录")
    try:
        sys.exit(publish(parser.parse_args().work))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
