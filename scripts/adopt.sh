#!/usr/bin/env sh
# 把 ai-dev-governance-template 引入已有项目。
# 默认策略：只新增文件，绝不覆盖已存在的文件；冲突会列出来由你决定。
set -eu

REPO="https://github.com/liuliubiu/ai-dev-governance-template.git"
REF="v1.0.0"
TARGET="."
MODE="shared"
FORCE=0
DRY=0

usage() {
  cat <<'EOF'
用法: sh adopt.sh [选项]

把 ai-dev-governance-template 引入已有项目根目录。默认不覆盖任何已存在文件。

  --target DIR     目标项目根目录（默认当前目录）
  --mode shared    治理文件进入目标仓库、团队共享（默认）
  --mode local     仅本机使用：把引入的文件写进 .git/info/exclude，不提交、不影响团队
  --ref TAG        模板版本（默认 v1.0.0）
  --repo URL       模板仓库地址（默认官方 HTTPS；私有仓库或走 SSH 时覆盖）
  --force          已存在且内容不同的文件也覆盖（升级时用）
  --dry-run        只打印将执行的动作，不写任何文件
  -h, --help       显示本帮助

示例:
  sh adopt.sh --target ../my-project --mode local
  sh adopt.sh --target ../my-project --mode shared --ref v1.0.0
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="${2:?--target 需要一个目录}"; shift 2 ;;
    --mode) MODE="${2:?--mode 需要 shared 或 local}"; shift 2 ;;
    --ref) REF="${2:?--ref 需要一个版本}"; shift 2 ;;
    --repo) REPO="${2:?--repo 需要仓库地址}"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) printf '未知参数: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done

case "$MODE" in
  shared|local) ;;
  *) printf '无效的 --mode: %s（只能是 shared 或 local）\n' "$MODE" >&2; exit 2 ;;
esac

[ -d "$TARGET" ] || { printf '目标目录不存在: %s\n' "$TARGET" >&2; exit 1; }
TARGET="$(cd "$TARGET" && pwd)"

TMP="$(mktemp -d 2>/dev/null || mktemp -d -t adopt)"
trap 'rm -rf "$TMP"' EXIT INT TERM

printf '>>> 拉取模板 %s @ %s\n' "$REPO" "$REF"
if ! git clone --quiet --depth 1 --branch "$REF" "$REPO" "$TMP/src" 2>"$TMP/clone.err"; then
  cat "$TMP/clone.err" >&2
  printf '拉取失败。检查版本号是否存在、网络与仓库访问权限（私有仓库改用 --repo 指定 SSH 地址）。\n' >&2
  exit 1
fi
SRC="$TMP/src"

NEW=0; UNCHANGED=0; CONFLICT=0
: > "$TMP/new"   # 本次真正新增的相对路径，供 local 模式生成忽略规则

copy_file() {
  rel="$1"
  s="$SRC/$rel"
  [ -f "$s" ] || return 0
  d="$TARGET/$rel"
  if [ -e "$d" ]; then
    if cmp -s "$s" "$d"; then
      UNCHANGED=$((UNCHANGED + 1))
    elif [ "$FORCE" = 1 ]; then
      NEW=$((NEW + 1))
      if [ "$DRY" = 0 ]; then mkdir -p "$(dirname "$d")"; cp "$s" "$d"; fi
      printf '覆盖  %s\n' "$rel"
    else
      CONFLICT=$((CONFLICT + 1))
      printf '冲突  %s（已存在且内容不同，已跳过；加 --force 可覆盖）\n' "$rel"
    fi
  else
    NEW=$((NEW + 1))
    if [ "$DRY" = 0 ]; then
      mkdir -p "$(dirname "$d")"; cp "$s" "$d"
      printf '%s\n' "$rel" >> "$TMP/new"
    fi
    printf '新增  %s\n' "$rel"
  fi
}

printf '>>> 目标: %s   模式: %s%s\n' "$TARGET" "$MODE" "$([ "$DRY" = 1 ] && printf '（dry-run，不写文件）' || true)"

# 1) 目录：整目录复制，但逐个文件判断是否已存在
for dir in architecture .agent tools .githooks .cursor .claude; do
  [ -d "$SRC/$dir" ] || continue
  ( cd "$SRC" && find "$dir" -type f ) > "$TMP/list"
  while IFS= read -r rel; do
    copy_file "$rel"
  done < "$TMP/list"
done

# 2) 单文件
for rel in AGENTS.md \
           scripts/install.sh scripts/install.ps1 \
           scripts/enable-git-hooks.sh scripts/enable-git-hooks.ps1 \
           tests/test_governance.py \
           pyproject.toml requirements.txt; do
  copy_file "$rel"
done

# 3) .gitignore 只在 shared 模式、且目标没有时才放；local 模式不碰
if [ "$MODE" = "shared" ]; then
  copy_file ".gitignore"
else
  printf '跳过  .gitignore（local 模式不改仓库文件；忽略规则写入 .git/info/exclude）\n'
fi

# 4) 示例 src：仅当目标还没有 src 目录时复制，帮助首次 validate 直接通过
if [ -d "$SRC/src" ] && [ ! -d "$TARGET/src" ]; then
  ( cd "$SRC" && find src -type f ) > "$TMP/list"
  while IFS= read -r rel; do
    copy_file "$rel"
  done < "$TMP/list"
  printf '提示  已复制示例模块 src/core、src/feature_demo，请尽快替换为真实模块\n'
else
  printf '跳过  src/（目标已有 src，或模板未提供示例）\n'
fi

# 5) README 永远不复制（那是模板的说明，不是目标项目的）
printf '跳过  README.md（保留目标项目自己的说明）\n'

# 6) local 模式：写入 .git/info/exclude
if [ "$MODE" = "local" ]; then
  if [ -e "$TARGET/.git" ]; then
    EXCL_FILE="$TARGET/.git/info/exclude"
    if [ "$DRY" = 0 ]; then
      [ -f "$EXCL_FILE" ] || { mkdir -p "$(dirname "$EXCL_FILE")"; : > "$EXCL_FILE"; }
      if grep -q "AI 治理模板" "$EXCL_FILE" 2>/dev/null; then
        printf '>>> .git/info/exclude 已含治理模板规则，未重复写入\n'
      elif [ ! -s "$TMP/new" ]; then
        printf '>>> 本次没有新增文件，无需写忽略规则\n'
      else
        {
          printf '\n# --- AI 治理模板（adopt.sh local 模式）---\n'
          printf '/.venv/\n'
          printf '*.egg-info/\n'
          while IFS= read -r rel; do
            case "$rel" in
              architecture/*|.agent/*|tools/*|.githooks/*|.cursor/*|.claude/*|src/*)
                printf '/%s/\n' "${rel%%/*}" ;;
              *)
                printf '/%s\n' "$rel" ;;
            esac
          done < "$TMP/new" | sort -u
        } >> "$EXCL_FILE"
        printf '>>> 已写入忽略规则: %s\n' "$EXCL_FILE"
      fi
    else
      printf '>>> [dry-run] 将把忽略规则追加到 %s\n' "$EXCL_FILE"
    fi
  else
    printf '警告：目标不是 git 仓库（无 .git），无法写 .git/info/exclude；请改用 --mode shared 或先 git init\n' >&2
  fi
fi

# 7) 汇总与后续步骤
printf '\n>>> 完成：新增 %s，未变化 %s，冲突跳过 %s\n' "$NEW" "$UNCHANGED" "$CONFLICT"
printf '\n后续步骤：\n'
printf '  1. 安装依赖：pip install -r requirements.txt && pip install -e .   （或运行 scripts/install.sh）\n'
printf '  2. 改 architecture/project.yml：source_roots、code_extensions、ignore_dirs\n'
printf '  3. 改 architecture/modules.yml：登记真实模块，删掉示例 core / feature_demo\n'
printf '  4. 运行 python -m tools.architecture.validate 与 python -m tools.architecture.generate\n'
if [ "$MODE" = "shared" ]; then
  printf '  5. 提交基线后执行：git config core.hooksPath .githooks（再 chmod +x .githooks/pre-commit）\n'
else
  printf '  5. 本机启用门禁：git config core.hooksPath .githooks（该配置仅本机生效，不会推送）\n'
  printf '  6. 用 git status --short 确认工作区仍干净；不要执行 git clean -fdX\n'
fi
