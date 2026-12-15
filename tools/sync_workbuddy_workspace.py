#!/usr/bin/env python3
"""把 WorkBuddy 活跃工作区（~/WorkBuddy）中尚未进入分类归档库的小体量内容，
以硬链接方式镜像到本仓库的 08_活跃工作区/ 目录（不额外占用磁盘）。

- 源目录：~/WorkBuddy（可用 --src 覆盖）
- 目标目录：<仓库>/08_活跃工作区（可用 --dst 覆盖）
- 排除：市场交易信号研究/douyin_research（已在 00-07 归档，且视频/抽帧体积大）、
        Worktrees（git worktree）、.workbuddy、缓存与视频/音频/编译产物、>30MB 单文件
- 幂等：源文件被替换后自动重新硬链接；源文件删除后同步清理目标端。
- 不触碰目标目录内以 "_" 开头的说明文件（如 _说明.md）。
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SRC = os.path.expanduser("~/WorkBuddy")
DEFAULT_DST = os.path.join(REPO_ROOT, "08_活跃工作区")

EXCLUDE_PREFIXES = (
    "市场交易信号研究/douyin_research",
    "Worktrees",
)
EXCLUDE_DIRS = {
    ".workbuddy", ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".idea", ".cache", ".ipynb_checkpoints",
}
EXCLUDE_SUFFIXES = (
    ".pyc", ".pyo", ".mp4", ".mov", ".avi", ".mkv", ".m4v", ".flv",
    ".m4a", ".wav", ".mp3", ".aac", ".zip", ".tar", ".gz", ".7z", ".rar",
)
EXCLUDE_NAMES = {".DS_Store", "Thumbs.db"}
MAX_BYTES = 30 * 1024 * 1024

README = """# 08_活跃工作区（~/WorkBuddy 镜像）

本目录是 WorkBuddy 活跃工作区 `~/WorkBuddy` 的硬链接镜像，由
`tools/sync_workbuddy_workspace.py` 自动维护，不额外占用磁盘空间。

- 包含：`spaces/`、`2026-xx-xx-*` 会话工作区、`市场交易信号研究/` 下的
  `etf_rotation`、`industry_thermometer`、`tech_brief` 等尚未归入 00-07 编号目录的小体量内容。
- 不包含：`市场交易信号研究/douyin_research`（已按类型归档在 00-07，视频/抽帧除外）、
  `Worktrees/`、`.workbuddy/`、缓存与音视频文件、单文件 >30MB。
- 新电脑恢复：克隆仓库后执行 `bash tools/restore_workbuddy_workspace.sh`，
  会把本目录内容复制/硬链接回 `~/WorkBuddy`。
"""


def excluded_rel(rel: str) -> bool:
    for p in EXCLUDE_PREFIXES:
        if rel == p or rel.startswith(p + "/"):
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=DEFAULT_SRC)
    ap.add_argument("--dst", default=DEFAULT_DST)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    src_root = os.path.abspath(args.src)
    dst_root = os.path.abspath(args.dst)
    if not os.path.isdir(src_root):
        print(f"[mirror] 源目录不存在，跳过：{src_root}")
        return 0

    expected = set()
    skipped_large = []
    stats = {"added": 0, "updated": 0, "unchanged": 0, "removed": 0}
    bytes_added = 0

    for dirpath, dirnames, filenames in os.walk(src_root):
        rel_dir = os.path.relpath(dirpath, src_root)
        rel_dir = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")
        dirnames[:] = [
            d for d in dirnames
            if d not in EXCLUDE_DIRS and not excluded_rel(f"{rel_dir}/{d}".lstrip("/"))
        ]
        for name in filenames:
            if name in EXCLUDE_NAMES or name.lower().endswith(EXCLUDE_SUFFIXES):
                continue
            rel = f"{rel_dir}/{name}".lstrip("/")
            if excluded_rel(rel):
                continue
            sp = os.path.join(dirpath, name)
            if os.path.islink(sp) or not os.path.isfile(sp):
                continue
            try:
                sst = os.lstat(sp)
            except OSError:
                continue
            if sst.st_size > MAX_BYTES:
                skipped_large.append((rel, sst.st_size))
                continue
            expected.add(rel)
            dp = os.path.join(dst_root, rel)
            os.makedirs(os.path.dirname(dp), exist_ok=True)
            try:
                if os.path.lexists(dp) and not os.path.isdir(dp):
                    dst_st = os.lstat(dp)
                    if dst_st.st_ino == sst.st_ino and dst_st.st_dev == sst.st_dev:
                        stats["unchanged"] += 1
                        continue
                    if args.dry_run:
                        stats["updated"] += 1
                        continue
                    os.unlink(dp)
                    status = "updated"
                else:
                    if args.dry_run:
                        stats["added"] += 1
                        bytes_added += sst.st_size
                        continue
                    status = "added"
                try:
                    os.link(sp, dp)
                except OSError:
                    shutil.copy2(sp, dp)
                stats[status] += 1
                if status == "added":
                    bytes_added += sst.st_size
            except OSError as e:
                print(f"[mirror] 跳过无法处理：{rel}（{e}）", file=sys.stderr)

    # 清理目标端已不存在的镜像文件（保留 _ 开头的说明文件）
    if os.path.isdir(dst_root):
        for dirpath, dirnames, filenames in os.walk(dst_root, topdown=False):
            for name in filenames:
                rel = os.path.relpath(os.path.join(dirpath, name), dst_root).replace(os.sep, "/")
                if rel.startswith("_"):
                    continue
                if rel not in expected:
                    if args.dry_run:
                        stats["removed"] += 1
                        continue
                    try:
                        os.unlink(os.path.join(dirpath, name))
                        stats["removed"] += 1
                    except OSError:
                        pass
            if dirpath != dst_root:
                try:
                    os.rmdir(dirpath)  # 仅空目录可删
                except OSError:
                    pass

    # 写入说明文件
    readme_path = os.path.join(dst_root, "_说明.md")
    if not args.dry_run and os.path.isdir(dst_root):
        if not os.path.exists(readme_path):
            with open(readme_path, "w", encoding="utf-8") as f:
                f.write(README)

    mode = "预览" if args.dry_run else "完成"
    print(
        f"[mirror] {mode}：新增 {stats['added']}（{bytes_added / 1e6:.1f}MB），"
        f"更新 {stats['updated']}，未变 {stats['unchanged']}，清理 {stats['removed']}"
    )
    if skipped_large:
        print(f"[mirror] 因超过 30MB 未镜像 {len(skipped_large)} 个文件：")
        for rel, size in sorted(skipped_large, key=lambda x: -x[1])[:10]:
            print(f"    {size / 1e6:7.1f}MB  {rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
