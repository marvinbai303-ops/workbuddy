#!/usr/bin/env python3
"""镜像 ~/.workbuddy 中需要跨电脑迁移的个人配置到仓库 09_WorkBuddy配置/。

同步内容（全部硬链接，不额外占磁盘）：
  1) profile/  <- ~/.workbuddy/user-<账号>/ 下的身份与长期记忆文件（SOUL/IDENTITY/USER/MEMORY 等）
  2) skills/   <- ~/.workbuddy/skills/ 下的实体技能目录（跳过 symlink，如连接器生成的 hithink-finance-*）
  3) memory/Documents_Workbuddy/ <- ~/Documents/Workbuddy/**/.workbuddy/memory/（含仓库根 .workbuddy/memory）
     memory/WorkBuddy/          <- ~/WorkBuddy/**/.workbuddy/memory/

排除：连接器凭据、auth/keyblob/device-id、数据库、缓存、日志、二进制、会话记录（projects / workspace/sessions）。
安全保护：某类源目录不存在或没有任何文件时，跳过该类（不清理目标端），避免新电脑尚未恢复时误删仓库内容。
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import shutil
import sys

HOME = os.path.expanduser("~")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_WB = os.path.join(HOME, ".workbuddy")
DEFAULT_DST = os.path.join(REPO_ROOT, "09_WorkBuddy配置")
MAX_BYTES = 20 * 1024 * 1024

EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv", ".DS_Store"}
EXCLUDE_SUFFIXES = (".pyc", ".pyo", ".DS_Store")

README = """# 09_WorkBuddy配置（个人配置与记忆镜像）

本目录由 `tools/sync_workbuddy_config.py` 自动维护（硬链接，不额外占磁盘），
随每日 12:00 同步任务一起提交、推送到 Gitee / GitHub。

| 子目录 | 来源 | 内容 |
|---|---|---|
| `profile/<账号id>/` | `~/.workbuddy/user-<账号>/` | `SOUL.md`、`IDENTITY.md`、`USER.md`、`MEMORY.md`、`workspace-state.json` 等账号资料 |
| `skills/<技能名>/` | `~/.workbuddy/skills/`（实体目录） | 自建/已安装技能。`hithink-finance-*` 等连接器创建的符号链接不镜像，新电脑装连接器即可 |
| `memory/Documents_Workbuddy/` | `~/Documents/Workbuddy/` 各项目的 `.workbuddy/memory/` | 主归档工作区的项目记忆（`MEMORY.md`、每日日志、automation 记忆） |
| `memory/WorkBuddy/` | `~/WorkBuddy/` 各项目的 `.workbuddy/memory/` | 活跃工作区的项目记忆 |

## 新电脑恢复

```bash
cd ~/Documents/Workbuddy
bash tools/restore_workbuddy_config.sh           # 只补齐缺失文件（不覆盖本机已有）
bash tools/restore_workbuddy_config.sh --force   # 覆盖已有同名文件
```

恢复后重新登录 WorkBuddy，技能与记忆即可在原路径生效。

## 明确不同步的 ~/.workbuddy 内容

- `auth/`、`keyblob`、`device-id*`、`connectors/`、`connectors-marketplace*`、`security/`、本地 `storage/local_storage`：账号凭据与本机状态，在新电脑重新登录/授权即可
- `binaries/`（1.4GB）、`app/`、`plugins/`、`extensions/`、`external-packages/`、`ima-file-viewer/`、`tencent-docx/`、`ai-doc-paper/`：程序与可重装依赖
- `cache/`、`logs/`、`traces/`、`audit-log/`、`blobs/`、`file-history/`、`file-tree-manifests/`、`changes-*`、`artifact-index/`、`clipboard-images/`：缓存与历史运行数据
- `projects/`、`workspace/sessions/`：会话记录（数百 MB，含工具输出快照），不随 git 同步
- `workbuddy.db`、`local_storage/`：本机 SQLite 状态与键值缓存
"""


def _link_or_copy(sp: str, dp: str) -> None:
    try:
        os.link(sp, dp)
    except OSError:
        shutil.copy2(sp, dp)


def mirror_dir(src_root: str, dst_root: str, expected: set[str], dry: bool, stats: dict) -> None:
    """把 src_root 下的普通文件（遵守排除规则）硬链接镜像到 dst_root。
    相对路径集合记录进 expected（相对 dst_root），供调用方最后统一清理。"""
    for dirpath, dirnames, filenames in os.walk(src_root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            if name == ".DS_Store" or name.lower().endswith(EXCLUDE_SUFFIXES):
                continue
            sp = os.path.join(dirpath, name)
            if os.path.islink(sp) or not os.path.isfile(sp):
                continue
            try:
                sst = os.lstat(sp)
            except OSError:
                continue
            if sst.st_size > MAX_BYTES:
                stats["skipped_large"].append(os.path.relpath(sp, src_root))
                continue
            rel = os.path.relpath(sp, src_root).replace(os.sep, "/")
            expected.add(rel)
            dp = os.path.join(dst_root, rel)
            os.makedirs(os.path.dirname(dp), exist_ok=True)
            try:
                if os.path.lexists(dp) and not os.path.isdir(dp):
                    dst_st = os.lstat(dp)
                    if dst_st.st_ino == sst.st_ino and dst_st.st_dev == sst.st_dev:
                        stats["unchanged"] += 1
                        continue
                    if dry:
                        stats["updated"] += 1
                        continue
                    os.unlink(dp)
                    status = "updated"
                else:
                    if dry:
                        stats["added"] += 1
                        stats["bytes"] += sst.st_size
                        continue
                    status = "added"
                _link_or_copy(sp, dp)
                stats[status] += 1
                if status == "added":
                    stats["bytes"] += sst.st_size
            except OSError as e:
                print(f"[config] 跳过无法处理：{rel}（{e}）", file=sys.stderr)


def prune_dir(dst_root: str, expected: set[str], dry: bool, stats: dict) -> None:
    """删除 dst_root 中不在 expected 内的文件（保留 _ 开头的说明文件）。"""
    if not os.path.isdir(dst_root):
        return
    for dirpath, dirnames, filenames in os.walk(dst_root, topdown=False):
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), dst_root).replace(os.sep, "/")
            if rel.startswith("_"):
                continue
            if rel not in expected:
                if dry:
                    stats["removed"] += 1
                    continue
                try:
                    os.unlink(os.path.join(dirpath, name))
                    stats["removed"] += 1
                except OSError:
                    pass
        if dirpath != dst_root:
            try:
                os.rmdir(dirpath)
            except OSError:
                pass


def find_memory_dirs(root: str, skip_prefixes: tuple[str, ...] = ()) -> list[str]:
    """找出 root 下所有 .workbuddy/memory 目录，返回包含 .workbuddy 的项目目录相对路径列表。"""
    found = []
    root = os.path.abspath(root)
    for dirpath, dirnames, _ in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        rel = "" if rel == "." else rel.replace(os.sep, "/")
        if rel and any(rel == p or rel.startswith(p + "/") for p in skip_prefixes):
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "__pycache__")]
        if os.path.basename(dirpath) == "memory" and os.path.basename(os.path.dirname(dirpath)) == ".workbuddy":
            proj = os.path.dirname(os.path.dirname(dirpath))
            rel_proj = os.path.relpath(proj, root)
            rel_proj = "" if rel_proj == "." else rel_proj.replace(os.sep, "/")
            found.append(rel_proj)
            dirnames[:] = []
    return sorted(set(found))


def new_stats() -> dict:
    return {"added": 0, "updated": 0, "unchanged": 0, "removed": 0, "bytes": 0, "skipped_large": []}


def merge(dst: dict, src: dict) -> None:
    for k in ("added", "updated", "unchanged", "removed", "bytes"):
        dst[k] += src[k]
    dst["skipped_large"].extend(src["skipped_large"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wb", default=DEFAULT_WB, help="~/.workbuddy 路径")
    ap.add_argument("--dst", default=DEFAULT_DST, help="仓库 09_WorkBuddy配置 路径")
    ap.add_argument("--docs", default=REPO_ROOT, help="Documents/Workbuddy 仓库根")
    ap.add_argument("--workbuddy", default=os.path.join(HOME, "WorkBuddy"), help="~/WorkBuddy 路径")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    wb = os.path.abspath(os.path.expanduser(args.wb))
    dst = os.path.abspath(args.dst)
    dry = args.dry_run
    total = new_stats()
    notes = []

    if not os.path.isdir(wb):
        print(f"[config] 未找到 {wb}，跳过全部配置同步")
        return 0

    os.makedirs(dst, exist_ok=True)

    # ---- 1) profile ----
    s = new_stats(); exp = set()
    user_dirs = sorted(d for d in os.listdir(wb)
                       if d.startswith("user-") and d != "user-display" and os.path.isdir(os.path.join(wb, d)))
    if user_dirs:
        for ud in user_dirs:
            src = os.path.join(wb, ud)
            sub_exp = set()
            # 复用 mirror_dir：先镜像到临时记录，再拼接前缀
            tmp_exp: set[str] = set()
            tmp_stats = new_stats()
            mirror_dir(src, os.path.join(dst, "profile", ud), tmp_exp, dry, tmp_stats)
            merge(s, tmp_stats)
            exp.update(f"{ud}/{x}" for x in tmp_exp)
        prune_dir(os.path.join(dst, "profile"), exp, dry, s)
        notes.append(f"profile: {sum(1 for _ in exp)} 个文件（{len(user_dirs)} 个账号目录）")
        merge(total, s)
    else:
        notes.append("profile: 无 user-* 目录，跳过")

    # ---- 2) skills ----
    s = new_stats(); exp = set()
    skills_src = os.path.join(wb, "skills")
    real_skills = []
    if os.path.isdir(skills_src):
        for name in sorted(os.listdir(skills_src)):
            p = os.path.join(skills_src, name)
            if os.path.islink(p):
                continue  # 连接器符号链接（如 hithink-finance-*）不镜像
            if os.path.isdir(p) and not name.startswith("."):
                real_skills.append(name)
    if real_skills:
        for name in real_skills:
            tmp_exp = set(); tmp_stats = new_stats()
            mirror_dir(os.path.join(skills_src, name), os.path.join(dst, "skills", name), tmp_exp, dry, tmp_stats)
            merge(s, tmp_stats)
            exp.update(f"{name}/{x}" for x in tmp_exp)
        prune_dir(os.path.join(dst, "skills"), exp, dry, s)
        notes.append(f"skills: {len(real_skills)} 个实体技能目录，{len(exp)} 个文件")
        merge(total, s)
    else:
        notes.append("skills: 无实体技能目录，跳过")

    # ---- 3) memory ----
    for label, root, skip in (
        ("Documents_Workbuddy", os.path.abspath(args.docs), ("08_活跃工作区", "09_WorkBuddy配置")),
        ("WorkBuddy", os.path.abspath(args.workbuddy), ("Worktrees",)),  # Worktrees 为 git worktree 副本，沿用 .gitignore 排除
    ):
        s = new_stats(); exp = set()
        if not os.path.isdir(root):
            notes.append(f"memory/{label}: 目录不存在，跳过")
            continue
        projs = find_memory_dirs(root, skip_prefixes=skip)
        if not projs:
            notes.append(f"memory/{label}: 无 .workbuddy/memory，跳过")
            continue
        base = os.path.join(dst, "memory", label)
        for proj in projs:
            src = os.path.join(root, proj, ".workbuddy", "memory") if proj else os.path.join(root, ".workbuddy", "memory")
            tmp_exp = set(); tmp_stats = new_stats()
            mirror_dir(src, os.path.join(base, proj, ".workbuddy", "memory"), tmp_exp, dry, tmp_stats)
            merge(s, tmp_stats)
            exp.update(f"{proj}/.workbuddy/memory/{x}" if proj else f".workbuddy/memory/{x}" for x in tmp_exp)
        prune_dir(base, exp, dry, s)
        notes.append(f"memory/{label}: {len(projs)} 个项目，{len(exp)} 个文件")
        merge(total, s)

    readme_path = os.path.join(dst, "_说明.md")
    if not dry and not os.path.exists(readme_path):
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(README)

    print(f"[config] {'预览' if dry else '完成'}：新增 {total['added']}（{total['bytes'] / 1e6:.2f}MB），"
          f"更新 {total['updated']}，未变 {total['unchanged']}，清理 {total['removed']}")
    for n in notes:
        print(f"    - {n}")
    if total["skipped_large"]:
        print(f"    跳过 >20MB 文件 {len(total['skipped_large'])} 个")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
