"""Return only the feature evidence needed for one question."""
import argparse

from tools.dev.verify import policy, selection
from tools.governance.config import load_config
from tools.governance.features import catalog


def query(term, limit=8):
    data = catalog(load_config())
    if not data:
        print("尚无功能清单，请核对 architecture/modules.yml 与实际入口。")
        return
    owners = {p["id"]: f for f in data["features"] for p in f["parts"]}
    needle = term.casefold().replace("\\", "/")
    hits, related, paths = set(), set(), set()
    shown = 0
    for f in data["features"]:
        for p in f["parts"]:
            fields = (f["name"], f["id"], f["purpose"], p["label"], p["file"], p.get("symbol"), p["module"])
            if needle not in " ".join(filter(None, fields)).casefold():
                continue
            hits.add(f["id"])
            paths.add(p["file"])
            if shown < limit:
                loc = "–".join(map(str, p["lines"])) if p["lines"] else "文件"
                print(f'{f["id"]} · {f["name"]} / {p["role"]} · {p["label"]} · {p["file"]} {loc}')
            shown += 1
    for edge in data["links"]:
        a, b = owners[edge["from"]]["id"], owners[edge["to"]]["id"]
        if a != b and hits.intersection((a, b)):
            related.add(f'{a} → {b}（{edge["kind"]}）')
    print(f"共 {shown} 处 · 关联", "、".join(sorted(related)[:limit]) or "无已登记关系")
    if hits:
        tier, _, checks = selection(dict(expected_features=list(hits), test_tier="T2"), paths, data, policy())
        print("建议检查", tier, "架构与治理", *(row["name"] for row, why in checks if not why.startswith("跳过")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("term")
    parser.add_argument("--limit", type=int, default=8)
    opt = parser.parse_args()
    query(opt.term, max(1, min(50, opt.limit)))
