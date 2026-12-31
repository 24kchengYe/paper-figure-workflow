"""Offline preparation for the two conversations before an image API request."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import quote

from PIL import Image

if __package__:
    from . import check_content, figure_library as library
else:
    import check_content
    import figure_library as library


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def token(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8"))[:16]


def require(data, *fields):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    for field in fields:
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Fill in {field}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def direction(path, *, approved_packet=False):
    plan = read_json(path)
    require(plan, "figure_id", "family", "goal", "evidence", "reference_plan",
            "asset_plan", "enough_when", "model", "size", "quality")
    profiles = plan.get("profiles")
    if not isinstance(profiles, list) or not profiles or not all(
        isinstance(p, str) and p.strip() for p in profiles
    ):
        raise ValueError("List approved profile names in profiles")
    try:
        scope = library.enforce(plan, path.parent)
    except (KeyError, TypeError, library.sqlite3.Error) as exc:
        raise ValueError(f"Check library configuration and search record: {exc}") from exc
    mode, rules = scope
    if mode == "shared" and rules.get("field_catalogue") and not approved_packet and not plan.get("field_plan"):
        raise ValueError("Review the primary field and record field_plan before requesting confirmation")
    return plan, token(plan), scope


def field_lines(plan, proposal=None):
    """Summarize a validated proposal without reading private material into the prompt."""
    info = plan.get("field_plan")
    if plan["scope"] != "shared" or not info:
        return []
    action = {"existing": "沿用现有领域", "new_field": "新增研究领域", "new_group": "新增大领域及研究领域"}
    lines = [f"{action[info['action']]}　{info['field_group']} → {info['field']}", ""]
    definition = (proposal or info).get("field_description")
    if definition:
        lines += ["范围　" + definition, ""]
    lines += ["归类依据　" + info["reason"], ""]
    if proposal and proposal["compared"]:
        lines += ["已查领域（本机总数）", ""]
        for row in proposal["compared"]:
            lines.append(f"- {row['field']}　{row['docs']} 篇文献 · {row['checked']} 张参考图 · {row['assets']} 件素材")
        lines.append("")
    elif info.get("searched_fields"):
        lines += ["已查领域　" + "、".join(info["searched_fields"]), ""]
    for k, label in (("tags", "研究标签"), ("borrow_fields", "跨领域借鉴")):
        if info.get(k):
            lines += [label + "　" + "、".join(info[k]), ""]
    if info.get("borrow_fields"):
        lines += ["借用的参考图和素材保留原归属。", ""]
    return lines


def direction_review(plan, proposal=None):
    lines = [f"# {plan['figure_id']} · {plan['family']}", "", plan["goal"], "", *field_lines(plan, proposal),
             "任务依据　" + plan["evidence"], "",
             "已有资料及缺口　" + str(plan.get("library_gaps", "仅限冻结清单")), "",
             "参考图　" + plan["reference_plan"], "", "素材　" + plan["asset_plan"], "",
             "充分条件　" + plan["enough_when"], "",
             f"拟用图像 API　{plan['model']} · {plan['size']} · {plan['quality']}", "",
             "拟用接口　" + " / ".join(plan["profiles"]), ""]
    info = plan.get("field_plan") if plan["scope"] == "shared" else None
    if info and info["action"] != "existing":
        lines.append("是否同意新增上述分类，并按此方向准备材料？")
    else:
        lines.append("是否按此方向准备材料？")
    return "\n".join(lines)


def read_item(base, raw):
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Missing local file path")
    file = (base / raw).resolve()
    if not file.is_file() or not file.stat().st_size:
        raise ValueError(f"Missing or empty file: {file.name}")
    return file, file.read_bytes()


def link(file):
    # Use local workspace links that Codex can preview directly.
    name = file.as_posix()
    return quote(name if name.startswith("/") else "/" + name, safe="/:-._")


def content_review(base, packet, prompt, plan, mode, restrictions):
    require(packet, "content_ledger")
    path = base / packet["content_ledger"]

    def guard(file, checksum, src):
        if mode == "benchmark":
            allowed = plan.get("task_sha256")
            if not isinstance(allowed, list) or checksum not in allowed:
                raise ValueError("Benchmark source outside frozen allowlist of task_sha256")
        else:
            library.guard(restrictions, file, checksum, src.get("title", ""), src.get("locator", ""))

    ledger, report = check_content.inspect(path, prompt, guard)
    if not report["ok"]:
        raise ValueError("Check content_ledger: " + " / ".join(report["issues"]))
    lines = ["## 读图问题", "", ledger["question"], "",
             f"[查看来源及内容清单]({link(path.resolve())})", "",
             f"提示词中已定位 {report['covered']} / {report['total']} 项必留内容的对应原句。"
             "请对照原文检查语义、漏项和矛盾，出图后再独立核验成图。", ""]
    levels = dict(exact="精确保留", meaning="保留含义", optional="可省略", design="画法选择")
    for item, row in zip(ledger["items"], report["items"]):
        where = f"提示词第 {row['prompt_line']} 行" if row["prompt_line"] else "未逐字写入"
        if row["status"] in ("missing", "needs_review"):
            where += " · 来源待核"
        lines.append(f"- {levels[row['level']]} · {row['id']} · {where}")
        if "prompt_span" in item:
            lines.append("  - 提示词原句　" + item["prompt_span"])
        if row["level"] == "exact":
            lines.append("  - 逐字保留　" + item["value"])
        if "readback" in item:
            lines.append("  - 成图核对　" + item["readback"])
        lines += ["  - 完整要求　" + item["instruction"], "  - 理由　" + item["reason"], ""]
    proof = {k: report[k] for k in ("ledger_sha256", "source_sha256", "covered", "total")}
    return lines, proof


def prepare(path):
    """Hash both the local evidence and the exact images to be sent, in order."""
    packet = read_json(path)
    require(packet, "direction", "direction_approval", "brief", "prompt", "coverage")
    base = path.parent
    plan, plan_id, (mode, restrictions) = direction(base / packet["direction"], approved_packet=True)
    if packet["direction_approval"] != plan_id:
        raise ValueError("Review the current direction with the user before selecting inputs")
    if packet.get("blocking_gaps") != []:
        raise ValueError("Resolve blocking gaps or change scope with the user")
    brief_path, brief = read_item(base, packet["brief"])
    prompt_path, raw_prompt = read_item(base, packet["prompt"])
    prompt = raw_prompt.decode("utf-8-sig")
    if not prompt.strip() or not brief.strip():
        raise ValueError("Brief and prompt must contain text")
    lines = [f"# {plan['figure_id']} · {plan['family']}", "", plan["goal"], "",
             "## 已确认的方向", "", *field_lines(plan),
             "资料范围　" + mode, "", "补充计划　" + str(plan.get("library_gaps", "仅限冻结清单")), "", "任务依据　" + plan["evidence"], "",
             "参考图　" + plan["reference_plan"], "", "素材　" + plan["asset_plan"], "",
             "充分条件　" + plan["enough_when"], "",
             "## 现有材料是否足够", "", packet["coverage"], "",
             "可选调整　" + str(packet.get("optional_notes", "无")), "",
             f"[任务依据与简报]({link(brief_path)})　[完整提示词]({link(prompt_path)})", "",
             f"拟用图像 API　{plan['model']} · {plan['size']} · {plan['quality']}",
             "允许的接口　" + " / ".join(plan["profiles"]), ""]
    preview, content = content_review(base, packet, prompt, plan, mode, restrictions)
    lines.extend(preview)
    items = packet.get("inputs")
    if not isinstance(items, list) or not items:
        raise ValueError("Select actual references and assets")
    roles, hashes, attachments = set(), {}, []
    for item in items:
        require(item, "id", "role", "path", "source", "borrow", "exclude")
        name, role = item["id"], item["role"]
        if name in hashes or role not in {"structure", "style", "asset", "content"}:
            raise ValueError("Use distinct IDs and recognized roles")
        file, data = read_item(base, item["path"])
        checksum = digest(data)
        if mode == "benchmark":
            if checksum not in restrictions:
                raise ValueError("Benchmark input outside the frozen allowlist")
        else:
            library.guard(restrictions, file, checksum, item.get("paper_title", ""), item["source"])
        if item.get("sha256") and item["sha256"] != checksum:
            raise ValueError(f"Hash mismatch for {name}")
        if checksum in hashes.values():
            raise ValueError(f"Duplicate file for {name}. Assign its primary role once")
        if "order" not in item:
            raise ValueError("Set an explicit image order or null for local use")
        order = item["order"]
        if order is not None:
            if type(order) is not int or order != len(attachments) + 1:
                raise ValueError("Attachments must appear in order starting at 1")
            attachments.append((file.name, data))
        elif not isinstance(item.get("local_use"), str) or not item["local_use"].strip():
            raise ValueError(f"State how local item {name} informs the prompt or checks")
        is_image = file.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
        if order is not None or is_image:
            with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as img:
                img.verify()
            is_image = True
        if role in {"structure", "style"} and not is_image and file.suffix.lower() not in {".svg", ".pdf"}:
            raise ValueError("A visual reference must be a figure file")
        if role in {"structure", "style"} and file.suffix.lower() == ".pdf":
            import fitz
            with fitz.open(stream=data, filetype="pdf") as pdf:
                if pdf.page_count != 1:
                    raise ValueError("Select an individual figure from the source bundle")
        roles.add(role)
        hashes[name] = checksum
        how = f"发送第 {order} 张" if order is not None else "仅本地 · " + str(item["local_use"])
        lines.extend([f"## {name} · {role} · {how}", "", f"来源　{item['source']}", "",
                      f"借用　{item['borrow']}", "", f"排除　{item['exclude']}", "",
                      f"[打开原文件]({link(file)})", ""])
        if is_image:
            lines.extend([f"![{name}]({link(file)})", ""])
    if not roles.intersection({"structure", "style"}) or "asset" not in roles:
        raise ValueError("Include a visual reference and a distinct task-specific asset")
    if not attachments and (not isinstance(packet.get("local_only_reason"), str) or not packet["local_only_reason"].strip()):
        raise ValueError("Explain the reason for keeping all files local")
    if not attachments:
        lines.extend(["全部文件仅本地使用　" + str(packet["local_only_reason"]), ""])
    proof = dict(direction_id=plan_id, packet_id=token(packet), brief_sha256=digest(brief),
                 prompt_sha256=digest(raw_prompt), file_hashes=hashes, content_check=content)
    proof["review_id"] = token(proof)
    lines += ["## 本次提交", "",
              f"按列出的顺序发送 {len(attachments)} 张图片和已核对的提示词。其余文件留在本地。", "",
              "请确认是否已足够，或指出希望补充、更换、排除的材料。", ""]
    return plan, proof, prompt, attachments, "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--direction", type=Path)
    mode.add_argument("--packet", type=Path)
    parser.add_argument("--preview", type=Path, help="Fresh local Markdown review file")
    args = parser.parse_args()
    try:
        if args.direction:
            plan, plan_id, (scope, rules) = direction(args.direction)
            proposal = rules.get("field_proposal") if scope == "shared" else None
            preview = direction_review(plan, proposal)
            result = dict(direction_id=plan_id, direction=plan, field_review=preview)
            if proposal:
                result["field_plan_id"] = proposal["field_plan_id"]
            if args.preview:
                if args.preview.suffix.lower() != ".md":
                    parser.error("Use a fresh --preview .md path for the direction")
                with args.preview.open("x", encoding="utf-8") as out:
                    out.write(preview)
                result["preview"] = str(args.preview)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if not args.preview or args.preview.suffix.lower() != ".md":
            parser.error("Provide a fresh --preview .md path to show the actual inputs")
        _, proof, _, _, review = prepare(args.packet)
        with args.preview.open("x", encoding="utf-8") as out:
            out.write(review)
        print(json.dumps(dict(preview=str(args.preview), **proof), ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
