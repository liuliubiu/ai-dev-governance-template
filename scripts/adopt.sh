#!/usr/bin/env sh
# 把 ai-dev-governance-template 引入已有项目（事务式）。
# 预检（只读）→ 装配/落位；任一步失败或被打断，按清单回滚，不留下半套文件。
# 默认策略：绝不覆盖已存在且内容不同的文件；冲突会列出来由你决定。
set -eu

REPO="https://github.com/liuliubiu/ai-dev-governance-template.git"
REF="v2.2.0"
REMOTE=0
TARGET="."
MODE="shared"
FORCE=0
UPGRADE=0
FROM_REF=""
DRY=0
MERGE_AGENTS=1
HOOK_CHAIN=1
SET_HOOKS=1

AGENTS_BEGIN="<!-- ai-dev-governance:begin -->"
AGENTS_END="<!-- ai-dev-governance:end -->"
HOOK_MARKER="ai-dev-governance-hook"

usage() {
  cat <<'EOF'
把 ai-dev-governance-template 引入已有项目根目录（事务式：失败自动回滚）。默认不覆盖已存在文件。

  --target DIR        目标项目根目录（默认当前目录）
  --mode shared       治理文件进入目标仓库、团队共享（默认）
  --mode local        仅本机使用：新增文件写进 .git/info/exclude，不改仓库既有文件
  --ref TAG           显式拉取远端版本，省略 --ref 与 --repo 时使用脚本所在模板
  --repo URL          从指定仓库拉取（请同时指定 --ref）
  --upgrade           仅替换能核实与旧版相同的模板文件，发现定制则中止
  --from-ref TAG      无旧版标识时指定本地模板仓库中的旧版标签
  --force             已存在且内容不同的文件也覆盖（先备份，失败时随事务还原）
  --dry-run           只做预检并打印将执行的动作，不写任何文件
  --no-merge-agents   已有 AGENTS.md 时不追加治理入口标记块（默认追加，仅 shared）
  --no-hook-chain     已有自定义提交或推送钩子时不链式保留（默认链式，仅 shared）
  --no-hooks          不自动设置 core.hooksPath=.githooks
  -h, --help          显示本帮助

示例:
  sh adopt.sh --target ../my-project --mode local
  sh adopt.sh --target ../my-project --mode shared --dry-run
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="${2:?--target 需要一个目录}"; shift 2 ;;
    --mode) MODE="${2:?--mode 需要 shared 或 local}"; shift 2 ;;
    --ref) REMOTE=1; REF="${2:?--ref 需要一个版本}"; shift 2 ;;
    --repo) REMOTE=1; REPO="${2:?--repo 需要仓库地址}"; shift 2 ;;
    --upgrade) UPGRADE=1; shift ;;
    --from-ref) FROM_REF="${2:?--from-ref 需要旧版标签}"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --no-merge-agents) MERGE_AGENTS=0; shift ;;
    --no-hook-chain) HOOK_CHAIN=0; shift ;;
    --no-hooks) SET_HOOKS=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) printf '未知参数: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

case "$MODE" in
  shared|local) ;;
  *) printf '无效的 --mode: %s（只能是 shared 或 local）\n' "$MODE" >&2; exit 2 ;;
esac

if [ "$UPGRADE" = 1 ] && [ "$FORCE" = 1 ]; then
  printf '禁止将 --upgrade 与 --force 合并使用。\n' >&2; exit 2
fi
[ -d "$TARGET" ] || { printf '目标目录不存在: %s\n' "$TARGET" >&2; exit 1; }
TARGET="$(cd "$TARGET" && pwd)"

TMP="$(mktemp -d 2>/dev/null || mktemp -d -t adopt)"

NEW=0; OVERWRITE=0; UNCHANGED=0; CONFLICT=0
APPEND_AGENTS=0
CHAIN_HOOK=""
CHAIN_HOOK_DONE=""
HOOKS_TOUCHED=0
EXCL_NEW=0
PHASE="plan"
COMMITTED=0

: > "$TMP/plan_new"
: > "$TMP/plan_overwrite"
: > "$TMP/blocked"
: > "$TMP/created"
: > "$TMP/dirs"

rollback() {
  set +e
  printf '\n!! 执行失败，开始回滚...\n' >&2
  # 1) 删除本次新建的文件（放在链式还原之前：链式换入的 pre-commit 也在 created 里）
  while IFS= read -r rel; do
    [ -n "$rel" ] && rm -f "$TARGET/$rel"
  done < "$TMP/created"
  # 2) 链式钩子还原：把原钩子从 pre-commit.repo 改回来
  for hook in $CHAIN_HOOK_DONE; do
    if [ -f "$TARGET/.githooks/$hook.repo" ]; then
      mv "$TARGET/.githooks/$hook.repo" "$TARGET/.githooks/$hook"
    fi
  done
  # 3) 还原被覆盖 / 追加 / 修改过的文件（$TMP/backup/<rel>）
  if [ -d "$TMP/backup" ]; then
    ( cd "$TMP/backup" && find . -type f -print ) > "$TMP/restore_list" 2>/dev/null
    while IFS= read -r brel; do
      rel="${brel#./}"
      [ -n "$rel" ] || continue
      mkdir -p "$(dirname "$TARGET/$rel")"
      cp -f "$TMP/backup/$rel" "$TARGET/$rel"
    done < "$TMP/restore_list"
  fi
  # 4) 若 exclude 是本次新建的，删掉
  if [ "$EXCL_NEW" = 1 ]; then rm -f "$EXCL_FILE"
  elif [ -f "$TMP/exclude-prev" ]; then cp "$TMP/exclude-prev" "$EXCL_FILE"; fi
  # 5) 删除本次新建的空目录（逆序）
  sort -r "$TMP/dirs" > "$TMP/dirs_rev" 2>/dev/null || true
  while IFS= read -r d; do
    [ -n "$d" ] && rmdir "$TARGET/$d" 2>/dev/null
  done < "$TMP/dirs_rev"
  # 6) 恢复 core.hooksPath
  if [ "$HOOKS_TOUCHED" = 1 ]; then
    if [ -s "$TMP/hookspath_prev" ]; then
      git -C "$TARGET" config core.hooksPath "$(cat "$TMP/hookspath_prev")" >/dev/null 2>&1
    else
      git -C "$TARGET" config --unset core.hooksPath >/dev/null 2>&1
    fi
  fi
  printf '!! 已回滚：本次新增已删除，被修改文件已还原。\n' >&2
}

on_exit() {
  rc=$?
  set +e
  if [ "$PHASE" = "exec" ] && [ "$COMMITTED" = 0 ]; then
    rollback
  fi
  rm -rf "$TMP" 2>/dev/null
  exit "$rc"
}

trap 'on_exit' EXIT

# ---------- 只读预检 ----------

check_ancestors() {
  rel="$1"
  old_ifs="$IFS"
  IFS='/'
  set -- $rel
  IFS="$old_ifs"
  total=$#
  i=0
  prefix=""
  for seg in "$@"; do
    i=$((i + 1))
    [ "$i" -lt "$total" ] || break
    if [ -z "$prefix" ]; then prefix="$seg"; else prefix="$prefix/$seg"; fi
    if [ -L "$TARGET/$prefix" ] || { [ -e "$TARGET/$prefix" ] && [ ! -d "$TARGET/$prefix" ]; }; then
      printf '%s：上级路径 %s 已被文件占用，无法创建目录\n' "$rel" "$prefix" >> "$TMP/blocked"
      return 1
    fi
  done
  return 0
}

same_content() {
  if [ "$UPGRADE" = 1 ] && grep -Fxq -- "$1" "$TMP/unchanged"; then return 0; fi
  cmp -s "$SRC/$1" "$TARGET/$1"
}

matches_previous() {
  [ "$UPGRADE" = 1 ] && grep -Fxq -- "$1" "$TMP/previous"
}

plan_file() {
  rel="$1"
  check_ancestors "$rel" || return 0
  if [ -L "$TARGET/$rel" ]; then
    printf '拒绝覆盖符号链接 %s\n' "$rel" >> "$TMP/blocked"
    return 0
  fi
  if [ -e "$TARGET/$rel" ]; then
    case "$rel" in
      architecture/*.yml|pyproject.toml|requirements.txt|.gitignore|.claude/settings.json|.cursor/*)
        printf '保留    %s（按项目配置手动合并）\n' "$rel"
        return 0 ;;
    esac
  fi
  s="$SRC/$rel"
  [ -f "$s" ] || return 0
  d="$TARGET/$rel"
  if [ -e "$d" ] || [ -L "$d" ]; then
    if [ ! -f "$d" ]; then
      CONFLICT=$((CONFLICT + 1))
      printf '冲突    %s（目标路径已存在但不是普通文件，跳过）\n' "$rel"
    elif same_content "$rel"; then
      UNCHANGED=$((UNCHANGED + 1))
    elif [ "$FORCE" = 1 ] || matches_previous "$rel"; then
      OVERWRITE=$((OVERWRITE + 1))
      printf '%s\n' "$rel" >> "$TMP/plan_overwrite"
      printf '更新    %s（已核对旧版或显式 --force）\n' "$rel"
    else
      CONFLICT=$((CONFLICT + 1))
      printf '冲突    %s（已存在且不同，请核实定制）\n' "$rel"
    fi
  else
    NEW=$((NEW + 1))
    printf '%s\n' "$rel" >> "$TMP/plan_new"
    check_ancestors "$rel" || true
    printf '新增    %s\n' "$rel"
  fi
}

plan_agents() {
  [ -f "$SRC/AGENTS.md" ] || return 0
  if [ ! -e "$TARGET/AGENTS.md" ]; then
    plan_file "AGENTS.md"
    return 0
  fi
  if [ -L "$TARGET/AGENTS.md" ] || [ ! -f "$TARGET/AGENTS.md" ]; then
    CONFLICT=$((CONFLICT + 1))
    printf '冲突    AGENTS.md（存在但不是普通文件，跳过）\n'
    return 0
  fi
  if grep -q "$AGENTS_BEGIN" "$TARGET/AGENTS.md" 2>/dev/null; then
    UNCHANGED=$((UNCHANGED + 1))
    printf '不变    AGENTS.md（已含治理入口标记块）\n'
    return 0
  fi
  if same_content "AGENTS.md"; then
    UNCHANGED=$((UNCHANGED + 1))
    return 0
  fi
  if [ "$MODE" = "local" ]; then
    printf '保留    AGENTS.md（已有内容；local 模式不改仓库文件，会话开头让 Agent 先读 .agent/PROTOCOL.md）\n'
    return 0
  fi
  if [ "$MERGE_AGENTS" = 0 ]; then
    CONFLICT=$((CONFLICT + 1))
    printf '冲突    AGENTS.md（已有内容且 --no-merge-agents；请自行让 Agent 先读 .agent/PROTOCOL.md）\n'
    return 0
  fi
  APPEND_AGENTS=1
  printf '追加    AGENTS.md（末尾追加治理入口标记块，原内容不动）\n'
}

plan_hook() {
  hook="$1"
  if [ -L "$TARGET/.githooks/$hook" ] || [ -L "$TARGET/.githooks" ]; then
    printf 'Refusing a symlinked hook %s\n' "$hook" >> "$TMP/blocked"
    return
  fi
  [ -f "$SRC/.githooks/$hook" ] || return 0
  d="$TARGET/.githooks/$hook"
  if [ ! -e "$d" ]; then
    NEW=$((NEW + 1))
    printf "%s\n" ".githooks/$hook" >> "$TMP/plan_new"
    check_ancestors ".githooks/$hook" || true
    printf "新增    .githooks/$hook\n"
    return 0
  fi
  if [ ! -f "$d" ]; then
    CONFLICT=$((CONFLICT + 1))
    printf "冲突    .githooks/$hook（不是普通文件，跳过）\n"
    return 0
  fi
  if same_content ".githooks/$hook"; then
    UNCHANGED=$((UNCHANGED + 1))
    return 0
  fi
  if grep -q "$HOOK_MARKER" "$d" 2>/dev/null; then
    if [ "$FORCE" = 1 ] || matches_previous ".githooks/$hook"; then
      OVERWRITE=$((OVERWRITE + 1))
      printf "%s\n" ".githooks/$hook" >> "$TMP/plan_overwrite"
      printf "覆盖    .githooks/$hook（核对旧版或显式 --force）\n"
    else
      CONFLICT=$((CONFLICT + 1))
      printf "冲突    .githooks/$hook（治理钩子版本不同，请核实定制）\n"
    fi
    return 0
  fi
  if [ "$UPGRADE" = 1 ]; then
    printf '升级时保留自定义钩子 %s，请先合并。\n' "$hook" >> "$TMP/blocked"
    return 0
  fi
  # 仓库原有的自定义钩子
  if [ "$MODE" = "shared" ] && [ "$HOOK_CHAIN" = 1 ]; then
    if [ -e "$TARGET/.githooks/$hook.repo" ] || [ -L "$TARGET/.githooks/$hook.repo" ]; then
      printf "预检失败：.githooks/$hook.repo 已存在，无法链式保留原钩子，请手动处理\n" >> "$TMP/blocked"
      return 0
    fi
    CHAIN_HOOK="$CHAIN_HOOK $hook"
    printf "链式    .githooks/$hook（原钩子移存 $hook.repo，原钩子仍须通过）\n"
    return 0
  fi
  if [ "$MODE" = "local" ]; then
    printf "预检失败：仓库已有自定义 .githooks/$hook，local 模式不改动仓库文件；请改用 --mode shared（链式）\n" >> "$TMP/blocked"
  else
    CONFLICT=$((CONFLICT + 1))
    printf "冲突    .githooks/$hook（--no-hook-chain；原钩子保留，治理检查不会接入）\n"
  fi
}

printf '>>> 目标: %s   模式: %s%s\n' "$TARGET" "$MODE" "$([ "$DRY" = 1 ] && printf '（dry-run，不写文件）' || true)"

if [ "$REMOTE" = 1 ]; then
printf '>>> 拉取模板 %s @ %s\n' "$REPO" "$REF"
if ! git clone --quiet --depth 1 --branch "$REF" "$REPO" "$TMP/src" 2>"$TMP/clone.err"; then
  cat "$TMP/clone.err" >&2
  printf '拉取失败。检查版本号是否存在、网络与仓库访问权限（私有仓库改用 --repo 指定 SSH 地址）。\n' >&2
  exit 1
fi
SRC="$TMP/src"
else
  SRC="$(cd "$(dirname "$0")/.." && pwd)"
  printf '>>> 使用本地模板 %s\n' "$SRC"
fi
[ "$SRC" != "$TARGET" ] || { printf '禁止向模板自身引入\n' >&2; exit 1; }

TEMPLATE_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f "$TARGET/.agent/PROTOCOL.md" ] || [ -f "$TARGET/tools/dev/plan_check.py" ]; then
  printf '>>> 已接入治理，检查升级路径。\n'
  if [ "$UPGRADE" = 0 ] && [ "$DRY" = 0 ]; then
    printf '已接入项目请先用 --upgrade --dry-run，避免混装版本。\n' >&2; exit 1
  fi
elif [ -z "$(find "$TARGET" -mindepth 1 -maxdepth 1 ! -name .git -print -quit)" ]; then
  printf '>>> 新项目，先确认 Git 初始基线和示例模块。\n'
else
  printf '>>> 已有项目首次接入，保留项目配置和业务源码。\n'
fi
if [ -e "$TARGET/.git" ]; then
  git -C "$TARGET" worktree list
  if ! git -C "$TARGET" rev-parse --verify HEAD >/dev/null 2>&1; then
    printf '提示：尚无 HEAD。先经本人确认建立初始基线，再启用钩子。\n'
    if [ "$SET_HOOKS" = 1 ] && [ "$DRY" = 0 ]; then
      printf '请先建立基线或用 --no-hooks 分步接入。\n' >&2; exit 1
    fi
  fi
fi
if [ "$UPGRADE" = 1 ]; then
  if command -v python >/dev/null 2>&1; then py=python; else py=python3; fi
  "$py" -B "$TEMPLATE_ROOT/tools/dev/upgrade.py" "$TARGET" "$TEMPLATE_ROOT" "$SRC" "$TMP/previous" "$FROM_REF"
fi

# 1) 目录：逐文件规划；.githooks/pre-commit 单独处理
for dir in architecture .agent tools .githooks .cursor .claude; do
  [ -d "$SRC/$dir" ] || continue
  ( cd "$SRC" && find "$dir" -type f ) > "$TMP/list"
  while IFS= read -r rel; do
    case "$rel" in
      .githooks/pre-commit|.githooks/pre-push|.githooks/*.repo|*/__pycache__/*|*.pyc|.agent/plans/*|.agent/reports/*|.agent/release.yml|architecture/features.yml|architecture/diagrams/*|architecture/generated/*|architecture/decisions/ADR-*) continue ;;
    esac
    plan_file "$rel"
  done < "$TMP/list"
done
# Do not import task history, personal receipts or project-specific maps.
if [ ! -e "$TARGET/.agent/plans/active.json" ] && [ ! -L "$TARGET/.agent/plans/active.json" ]; then
  check_ancestors ".agent/plans/active.json" || true
  printf '%s\n' ".agent/plans/active.json" >> "$TMP/plan_new"
  NEW=$((NEW + 1))
  printf '新增    .agent/plans/active.json（空计划）\n'
fi
plan_hook pre-commit
plan_hook pre-push

# 2) 单文件
for rel in scripts/install.sh scripts/install.ps1 \
           scripts/enable-git-hooks.sh scripts/enable-git-hooks.ps1 \
           tests/test_governance.py tests/test_features.py tests/test_workflow.py \
           pyproject.toml requirements.txt; do
  plan_file "$rel"
done

# 3) AGENTS.md：缺失则放入口版；已有则追加标记块（shared）或跳过（local / --no-merge-agents）
plan_agents

# 4) .gitignore 只在 shared 模式且目标没有时才放；local 不碰
if [ "$MODE" = "shared" ]; then
  plan_file ".gitignore"
else
  printf '跳过    .gitignore（local 模式不改仓库文件；忽略规则写入 .git/info/exclude）\n'
fi

# 5) 示例 src：仅当目标还没有 src 目录时复制
if [ "$UPGRADE" = 0 ] && [ -d "$SRC/src/core" ] && [ -d "$SRC/src/feature_demo" ] && [ ! -d "$TARGET/src" ]; then
  ( cd "$SRC" && find src/core src/feature_demo -type f \( -name "__init__.py" -o -name ".gitkeep" \) ) > "$TMP/list"
  while IFS= read -r rel; do
    plan_file "$rel"
  done < "$TMP/list"
  printf '提示    已复制示例模块 src/core、src/feature_demo，请尽快替换为真实模块\n'
else
  printf '跳过    src/（目标已有 src，或模板未提供示例）\n'
fi

# 6) README 永不复制
printf '跳过    README.md（保留目标项目自己的说明）\n'

# 7) core.hooksPath 计划
if [ "$SET_HOOKS" = 1 ]; then
  if [ -e "$TARGET/.git" ]; then
    printf '设置    core.hooksPath = .githooks（本机 git 配置）\n'
  else
    printf '提示    目标还不是 git 仓库，跳过 core.hooksPath（提交基线后执行 git config core.hooksPath .githooks）\n'
  fi
fi

if [ "$SET_HOOKS" = 1 ] && [ -e "$TARGET/.git" ]; then
  current="$(git -C "$TARGET" config --get core.hooksPath || true)"
  if [ -n "$current" ] && [ "$current" != ".githooks" ]; then
    printf '已设置其他钩子路径，请先合并或使用 --no-hooks。\n' >> "$TMP/blocked"
  fi
  if [ -z "$current" ]; then
    hooks_dir="$(git -C "$TARGET" rev-parse --path-format=absolute --git-path hooks)"
    for old in "$hooks_dir"/*; do
      case "$old" in *.sample) continue ;; esac
      if [ -f "$old" ] && [ -x "$old" ]; then
        printf '默认钩子目录已有自定义脚本，请先合并或使用 --no-hooks。\n' >> "$TMP/blocked"
        break
      fi
    done
  fi
fi
if [ "$MODE" = "local" ] && [ ! -e "$TARGET/.git" ]; then
  printf 'local 模式需要已初始化的 Git 仓库。\n' >> "$TMP/blocked"
fi
if [ "$MODE" = "local" ] && [ -e "$TARGET/.git" ]; then
  git -C "$TARGET" -c core.quotePath=false ls-files > "$TMP/tracked"
  if grep -Fxf "$TMP/tracked" "$TMP/plan_overwrite" "$TMP/plan_new" >/dev/null; then
    printf 'local 模式禁止写入已跟踪的文件。请手动合并。\n' >> "$TMP/blocked"
  fi
fi
if [ "$UPGRADE" = 1 ] && [ "$CONFLICT" -gt 0 ]; then
  printf '发现定制或来源不明的文件，先逐项合并，禁止半套升级。\n' >> "$TMP/blocked"
fi
# ---------- 预检结论 ----------
if [ -s "$TMP/blocked" ]; then
  printf '\n>>> 预检未通过，未写入任何文件：\n' >&2
  while IFS= read -r line; do
    [ -n "$line" ] && printf '  - %s\n' "$line" >&2
  done < "$TMP/blocked"
  exit 1
fi

printf '\n>>> 计划：新增 %s，覆盖 %s，未变化 %s，冲突跳过 %s\n' "$NEW" "$OVERWRITE" "$UNCHANGED" "$CONFLICT"
if [ "$DRY" = 1 ]; then
  printf '>>> dry-run：以上仅为计划，未写入任何文件。\n'
  exit 0
fi

# ---------- 执行（失败由 EXIT trap 回滚） ----------
PHASE="exec"

backup_file() {
  rel="$1"
  [ -e "$TARGET/$rel" ] || return 0
  mkdir -p "$(dirname "$TMP/backup/$rel")"
  cp "$TARGET/$rel" "$TMP/backup/$rel"
}

create_parents() {
  dir="$1"
  [ -n "$dir" ] && [ "$dir" != "." ] || return 0
  old_ifs="$IFS"
  IFS='/'
  set -- $dir
  IFS="$old_ifs"
  prefix=""
  for seg in "$@"; do
    if [ -z "$prefix" ]; then prefix="$seg"; else prefix="$prefix/$seg"; fi
    if [ ! -d "$TARGET/$prefix" ]; then
      mkdir "$TARGET/$prefix"
      printf '%s\n' "$prefix" >> "$TMP/dirs"
    fi
  done
}

# 1) 新建文件
written=0
while IFS= read -r rel; do
  [ -n "$rel" ] || continue
  create_parents "$(dirname "$rel")"
  if [ "$rel" = ".agent/plans/active.json" ]; then
    printf '%s\n' '{"task_id":"NO-ACTIVE-TASK","title":"No active task","status":"idle","summary":"","approved_modules":[],"allowed_paths":[]}' > "$TARGET/$rel"
  else
    cp "$SRC/$rel" "$TARGET/$rel"
  fi
  printf '%s\n' "$rel" >> "$TMP/created"
  written=$((written + 1))
  if [ "${ADOPT_DEBUG_FAIL_AFTER:-0}" != "0" ] && [ "$written" -ge "${ADOPT_DEBUG_FAIL_AFTER}" ]; then
    printf 'ADOPT_DEBUG_FAIL_AFTER 触发（测试用，模拟写第 %s 个文件后失败）\n' "$written" >&2
    exit 1
  fi
done < "$TMP/plan_new"

# 2) 覆盖（先备份）
while IFS= read -r rel; do
  [ -n "$rel" ] || continue
  backup_file "$rel"
  cp "$SRC/$rel" "$TARGET/$rel"
done < "$TMP/plan_overwrite"

# 3) 链式钩子：原钩子改名，换入治理钩子
for hook in $CHAIN_HOOK; do
  mv "$TARGET/.githooks/$hook" "$TARGET/.githooks/$hook.repo"
  CHAIN_HOOK_DONE="$CHAIN_HOOK_DONE $hook"
  cp "$SRC/.githooks/$hook" "$TARGET/.githooks/$hook"
  printf "%s\n" ".githooks/$hook" >> "$TMP/created"
done

# 4) 给已有 AGENTS.md 追加治理入口标记块
if [ "$APPEND_AGENTS" = 1 ]; then
  backup_file "AGENTS.md"
  {
    printf '\n'
    printf '%s\n' "$AGENTS_BEGIN"
    printf '## AI 开发治理协议（ai-dev-governance-template 引入）\n\n'
    printf 'AI 开发先读 `.agent/PROTOCOL.md` 与 `.agent/prompts/00-orchestrate.md`，遵循计划审批、功能核对和人工验收流程。\n'
    printf '%s\n' "$AGENTS_END"
  } >> "$TARGET/AGENTS.md"
fi

# 5) local 模式：把本次实际新增的路径写进 .git/info/exclude
if [ "$MODE" = "local" ]; then
  if [ -e "$TARGET/.git" ]; then
    EXCL_FILE="$(git -C "$TARGET" rev-parse --path-format=absolute --git-path info/exclude)"
    if [ ! -s "$TMP/created" ]; then
      printf '>>> 本次没有新增文件，未写忽略规则\n'
    else
      if [ ! -f "$EXCL_FILE" ]; then
        mkdir -p "$(dirname "$EXCL_FILE")"
        : > "$EXCL_FILE"
        EXCL_NEW=1
      else
        cp "$EXCL_FILE" "$TMP/exclude-prev"
      fi
      {
        printf '\n# --- AI 治理模板（adopt.sh local 模式）---\n'
        printf '/.venv/\n'
        printf '*.egg-info/\n__pycache__/\n'
        while IFS= read -r rel; do
          [ -n "$rel" ] || continue
          case "$rel" in
            architecture/*|.agent/*)
              printf '/%s/\n' "${rel%%/*}" ;;
            *)
              printf '/%s\n' "$rel" ;;
          esac
        done < "$TMP/created" | sort -u
      } > "$TMP/exclusions"
      while IFS= read -r rule; do
        grep -Fqx -- "$rule" "$EXCL_FILE" || printf '%s\n' "$rule" >> "$EXCL_FILE"
      done < "$TMP/exclusions"
      printf '>>> 已写入忽略规则: %s\n' "$EXCL_FILE"
    fi
  else
    printf '警告：目标不是 git 仓库（无 .git），无法写 .git/info/exclude；请改用 --mode shared 或先 git init\n' >&2
  fi
fi

# 已有项目可能有自己的 .gitignore，凭据和报告始终留在本地。
if [ "$MODE" = "shared" ] && [ -e "$TARGET/.git" ]; then
  EXCL_FILE="$(git -C "$TARGET" rev-parse --path-format=absolute --git-path info/exclude)"
  if [ -f "$EXCL_FILE" ]; then cp "$EXCL_FILE" "$TMP/exclude-prev"
  else mkdir -p "$(dirname "$EXCL_FILE")"; EXCL_NEW=1; fi
  for rule in '/.agent/plans/**/approval.json' '/.agent/reports/' '/architecture/diagrams/changes.html'; do
    grep -Fqx -- "$rule" "$EXCL_FILE" 2>/dev/null || printf '\n%s\n' "$rule" >> "$EXCL_FILE"
  done
fi
# 6) 自动设置 core.hooksPath 并回读验证
if [ "$SET_HOOKS" = 1 ]; then
  if [ -e "$TARGET/.git" ]; then
    prev="$(git -C "$TARGET" config --local --get core.hooksPath 2>/dev/null || true)"
    printf '%s' "$prev" > "$TMP/hookspath_prev"
    git -C "$TARGET" config core.hooksPath .githooks
    HOOKS_TOUCHED=1
    now="$(git -C "$TARGET" config --get core.hooksPath 2>/dev/null || true)"
    if [ "$now" = ".githooks" ]; then
      printf '>>> core.hooksPath 已设置并验证: .githooks\n'
    else
      printf 'core.hooksPath 回读异常（得到: %s）\n' "$now" >&2; exit 1
    fi
  fi
fi

if [ "${ADOPT_DEBUG_FAIL_POINT:-}" = "final" ]; then
  printf 'ADOPT_DEBUG_FAIL_POINT=final 触发（测试用，模拟落位完成后失败）\n' >&2
  exit 1
fi

for hook in pre-commit pre-push; do
  if [ "$MODE" = "local" ] && grep -Fxq ".githooks/$hook" "$TMP/tracked" 2>/dev/null; then continue; fi
  if [ -f "$TARGET/.githooks/$hook" ] && grep -q "$HOOK_MARKER" "$TARGET/.githooks/$hook"; then
    chmod +x "$TARGET/.githooks/$hook"
  fi
done

if [ "$SET_HOOKS" = 1 ] && [ -e "$TARGET/.git" ]; then
  for hook in pre-commit pre-push; do
    if [ ! -x "$TARGET/.githooks/$hook" ] || ! grep -q "$HOOK_MARKER" "$TARGET/.githooks/$hook"; then
      printf '治理钩子未正确安装 %s，回滚。\n' "$hook" >&2; exit 1
    fi
  done
fi
COMMITTED=1
printf '\n>>> 完成：新增 %s，覆盖 %s，未变化 %s，冲突跳过 %s\n' "$NEW" "$OVERWRITE" "$UNCHANGED" "$CONFLICT"
printf '\n后续步骤：\n'
printf '  1. 安装依赖：pip install -r requirements.txt && pip install -e .   （或运行 scripts/install.sh；Python 工具至少需要 PyYAML）\n'
printf '  2. 改 architecture/project.yml：source_roots、code_extensions、ignore_dirs\n'
printf '  3. 改 architecture/modules.yml：登记真实模块，删掉示例 core / feature_demo\n'
printf '  4. 依照 .agent/prompts/04-adopt-into-project.md 构建 architecture/features.yml，再运行 python -m tools.architecture.generate 和 python -m tools.architecture.validate\n'
printf '  5. 体检：python -m tools.dev.doctor\n'
if [ "$MODE" = "shared" ]; then
  printf '  6. 确认忽略审批凭据与临时报告，按计划验收基线，不能直接提交\n'
else
  printf '  6. 用 git status --short 确认工作区仍干净；不要执行 git clean -fdX\n'
fi
