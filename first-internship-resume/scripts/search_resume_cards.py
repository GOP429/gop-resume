"""Retrieve local résumé reference cards using short role and experience tags."""

import argparse
import json
import re
import unicodedata
from pathlib import Path


LIBRARY = Path(__file__).resolve().parents[1] / "references" / "resume-library.json"
INTERVIEWER = LIBRARY.with_name("technical-interviewer.json")
ROLE_STACK = LIBRARY.with_name("agent-role-stack.json")


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    # “Agent 开发” and “Agent开发” are common spellings of the same role.
    return re.sub(r"(?<=[\u3400-\u9fff])\s+|\s+(?=[\u3400-\u9fff])", "", text.strip())


def match_positions(text, terms):
    positions = []
    for term in terms:
        term = normalize(term)
        pattern = re.escape(term)
        if term[0].isascii() and term[0].isalnum():
            pattern = r"(?<![a-z0-9])" + pattern
        if term[-1].isascii() and term[-1].isalnum():
            pattern += r"(?![a-z0-9])"
        match = re.search(pattern, text)
        if match:
            positions.append(match.start())
    return positions


def case_positions(text, case, excluded=""):
    terms = case["terms"]
    if match_positions(text, case.get("context_terms", [])):
        terms = terms + case.get("contextual_terms", [])
    if excluded:
        terms = [term for term in terms if not match_positions(excluded, [term])]
    return match_positions(text, terms)


def predict_stack(library, project, limit):
    """Rank recognition prompts by project functionality, independently of applicant evidence."""
    project = normalize(project)
    matches = []
    for group in library:
        for collection in ("term_topics", "stack_topics"):
            for entry in group.get(collection, []):
                cues = match_positions(project, entry.get("project_terms", []))
                cues.extend(case_positions(project, entry))
                if cues:
                    matches.append((-len(set(cues)), min(cues), entry["card"]))
    matches.sort(key=lambda item: item[:2])
    return [dict(card, candidate_only=True) for _, _, card in matches[:limit]]


def role_stack_candidates(library, role, topic):
    """Browse role vocabulary. Every match is a prompt for recognition."""
    catalog = json.loads(ROLE_STACK.read_text(encoding="utf-8"))
    group = next(group for group in library if group["role_card"]["id"] == catalog["role_card_id"])
    if not role.strip() or not match_positions(normalize(role), group["role_terms"]):
        return []

    topic = normalize(topic)
    result = []
    for area in catalog["areas"]:
        summary = {"id": area["id"], "label": area["label"], "candidate_only": True}
        if not topic:
            result.append(dict(summary, groups=list(area["groups"])))
            continue

        whole_area = topic == area["id"] or bool(match_positions(normalize(area["label"]), [topic]))
        groups = {}
        for title, options in area["groups"].items():
            if whole_area or match_positions(normalize(title), [topic]):
                groups[title] = options
            else:
                matching = {name: action for name, action in options.items()
                            if match_positions(normalize(name), [topic])}
                if matching:
                    groups[title] = matching
        if groups:
            result.append(dict(summary, groups=groups))
    return result


def split_evidence(text):
    """Keep affirmative actions and suppress cues also mentioned as doubtful."""
    other_actor = r"(?:队友|同学|老师|导师|同事|别人|他人|其他人|团队)"
    boundary = (r"[。！？!?；;\n]|(?:[,，]\s*(?:但是|但|而)?|但是|但|而)(?=我|本人)"
                rf"|[,，]\s*(?=[^,，。；;]{{1,30}}(?:是|由|归|交给){other_actor})")
    pieces = re.split(boundary, unicodedata.normalize("NFKC", text).casefold())
    doubtful = re.compile(
        r"(?:没(?:有)?|未(?:曾)?|不曾)(?:亲自|实际|独立)?(?:用|使|做|写|装|接|学|负责|参与|实现|开发|测|验证|核对|操作|试|运行|搭建)"
        r"|(?:不会|不确定|记不清|想不起|不记得|不清楚|不熟悉|是否用过|可能用过|好像用过|只(?:是)?(?:听过|看过|旁观)|(?:想|准备|打算|计划)(?:要)?(?:学|试|用|做)|希望(?:学|用))"
        r"|(?:想了解|想知道|听说过|听别人讲|教程里|示例里|参考简历|招聘要求|岗位要求|职位要求|jd.{0,4}(?:要求|优先)|是什么意思)"
        r"|\b(?:never used|haven't used|not familiar with|want to learn)\b"
        rf"|{other_actor}(?:在课(?:堂)?上)?(?:演示|示范|讲解)"
        rf"|{other_actor}(?:来|帮忙|负责|提供|实现|开发|操作|编写|搭|接|运行|做|写|用|测|处理|给的)"
        rf"|(?:是|由|归|交给){other_actor}"
        r"|(?:非本人|不是我|并非我)(?:亲自)?(?:写|用|做|开发|实现|负责|操作|运行)?"
    )
    confirmed, excluded = [], []
    for piece in map(normalize, pieces):
        if doubtful.search(piece):
            excluded.append(piece)
        elif piece:
            confirmed.append(piece)
    return confirmed, "\n".join(excluded)


def reference_view(card, task):
    if task == "write":
        return {"id": card["id"], "purpose": "writing_style", "reference_only": True,
                "style_rule": card["style_rule"], "writing_examples": card["writing_examples"]}
    if task == "review":
        return {"id": card["id"], "purpose": "review", "reference_only": True,
                "audit": card["audit"], "evidence_tip": card["evidence_tip"]}
    if task in ("terms", "stack"):
        return dict(card, candidate_only=True)
    return card


def retrieve(library, role, topic, task, limit, confirmed_skill=""):
    role, topic = map(normalize, (role, topic))
    actions, excluded = split_evidence(confirmed_skill)
    if not actions:
        return []
    ranked_cases = []
    role_cards = []
    collection = {"terms": "term_topics", "stack": "stack_topics"}.get(task, "cases")
    for group in library:
        eligible = []
        for case in group.get(collection, []):
            evidence = [pos for action in actions for pos in case_positions(action, case, excluded)]
            if not evidence:
                continue
            positions = case_positions(topic, case) if topic else evidence
            if positions:
                eligible.append((-len(positions), min(positions), case["card"]))
        if not eligible:
            continue
        if task == "search":
            if not role or match_positions(role, group["role_terms"]):
                role_cards.append(group["role_card"])
        else:
            ranked_cases.extend(eligible)

    ranked_cases.sort(key=lambda item: item[:2])
    cards = [card for _, _, card in ranked_cases] + role_cards
    return [reference_view(card, task) for card in cards[:limit]]


def interview_question(cards, gap):
    bank = json.loads(INTERVIEWER.read_text(encoding="utf-8"))
    reference_id = cards[0]["id"] if cards else None
    context = bank["contexts"].get(reference_id, {})
    # Select a complete pair so a topic-specific question never inherits unrelated options.
    probe = context.get(gap, bank["gaps"][gap])
    question = probe["question"].format(subject=context.get("subject", "这个项目"))
    return {
        "interviewer": "技术面试官",
        "reference": reference_id,
        "gap": gap,
        "question": question,
        "options": probe["options"],
        **({"multiple": True} if probe.get("multiple") else {}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", default="", help="Applicant's selected role; include it with every role-stack topic lookup")
    parser.add_argument("--confirmed-skill", default="",
                        help="De-identified skill or action confirmed by the applicant for this resume")
    parser.add_argument("--topic", default="", help="Experience keywords, or an area ID, group or tool for role-stack")
    parser.add_argument("--project", default="", help="De-identified project functions for prediction only")
    parser.add_argument("--task", choices=("write", "review", "search", "interview", "terms", "stack", "predict", "role-stack"), default="write")
    parser.add_argument("--gap", choices=("ownership", "method", "decision", "tool-use", "verification", "impact"),
                        help="Missing fact for a single interview question")
    parser.add_argument("--limit", type=int, choices=(1, 2), default=2,
                        help="Maximum reference cards; role-stack returns the complete matching catalog section")
    args = parser.parse_args()
    if args.task == "interview" and not args.gap:
        parser.error("--task interview requires --gap")
    if args.gap and args.task != "interview":
        parser.error("--gap is only used for --task interview")
    if args.task != "predict" and args.project:
        parser.error("--project is only used for --task predict")
    if args.task == "predict" and (args.role or args.topic or args.confirmed_skill):
        parser.error("--task predict takes project context via --project")
    if args.task == "role-stack":
        if args.topic.strip() and not args.role.strip():
            parser.error('role-stack 每次都要携带用户选定的岗位：--task role-stack --role "<目标岗位>"，查分组时再加 --topic <方向ID>')
        if args.confirmed_skill:
            parser.error("--task role-stack takes a target role and optional catalog topic, not applicant evidence")
        library = json.loads(LIBRARY.read_text(encoding="utf-8"))
        result = role_stack_candidates(library, args.role, args.topic)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    query = args.project if args.task == "predict" else args.confirmed_skill
    if not query.strip():
        print("[]")
        return
    library = json.loads(LIBRARY.read_text(encoding="utf-8"))
    if args.task == "predict":
        result = predict_stack(library, query, args.limit)
    else:
        result = retrieve(library, args.role, args.topic, args.task, args.limit, query)
        if args.task == "interview" and result:
            result = interview_question(result, args.gap)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
