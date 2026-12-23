"""Behavioral checks for the public reference-card CLI, using fictional inputs."""

import json
import subprocess
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "search_resume_cards.py"


def query(task, *args):
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--task", task, *args],
        capture_output=True, check=True, encoding="utf-8",
    )
    return json.loads(result.stdout)


class ReferenceCardsTest(unittest.TestCase):
    def test_style_examples_have_a_separate_audit_view(self):
        topics = {"AG-RAG": "文档检索", "AG-TOOL": "工具调用", "AG-EVAL": "核对引用",
                  "AG-BROWSER": "浏览器自动化", "AG-RECOVERY": "失败重跑",
                  "AG-INDEX": "增量索引", "AG-FLOW": "多轮交互"}
        for card_id, topic in topics.items():
            with self.subTest(card_id=card_id):
                args = ["--role", "Agent开发", "--confirmed-skill", topic]
                style, = query("write", *args)
                audit, = query("review", *args)
                self.assertEqual(style["id"], card_id)
                self.assertEqual(audit["id"], card_id)
                self.assertEqual(style["purpose"], "writing_style")
                self.assertEqual(audit["purpose"], "review")
                self.assertTrue(style["reference_only"] and audit["reference_only"])
                self.assertTrue(style["style_rule"] and audit["audit"] and audit["evidence_tip"])
                self.assertNotIn("writing_examples", audit)
                self.assertNotIn("evidence_tip", style)
                examples = style["writing_examples"]
                self.assertEqual(len(examples), 2)
                for example in examples:
                    self.assertTrue(example["confirmed"] and example["resume"])

    def test_confirmation_and_ownership(self):
        cases = [
            ("没用过RAG", []), ("向量检索是同学接的", []), ("想学工具调用", []),
            ("JD要求会RAG", []), ("我只会Python", []), ("负责活动签到", []),
            ("我会RAG，但我其实没做过RAG", []), ("RAG不是我做的", []),
            ("我没用过RAG，但我做过工具调用", ["AG-TOOL"]),
            ("我做过工具调用，向量检索是队友做的", ["AG-TOOL"]),
            ("老师搭好了RAG，我只核对引用", ["AG-EVAL"]),
            ("模型没给编号时我检查工具返回的缺参提示", ["AG-TOOL"]),
            ("点开回答后面的出处，对照原文，看它到底支不支持这句话", ["AG-EVAL"]),
        ]
        for evidence, expected in cases:
            with self.subTest(evidence=evidence):
                cards = query("write", "--confirmed-skill", evidence)
                self.assertEqual([c["id"] for c in cards], expected)

    def test_recognition_and_prediction_stay_candidates(self):
        self.assertEqual(query("terms", "--confirmed-skill", "对照原文核对纸样的错别字"), [])
        terms, = query("terms", "--confirmed-skill", "我用问题查回相关的原文段落")
        self.assertEqual(terms["id"], "TERM-RETRIEVE")
        self.assertTrue(terms["candidate_only"])
        predicted = query("predict", "--project", "按章节拆开手册，让用户查到对应条文")
        self.assertIn("TERM-RETRIEVE", [c["id"] for c in predicted])
        self.assertTrue(all(c["candidate_only"] for c in predicted))
        self.assertEqual(query("write", "--role", "Agent开发"), [])
        self.assertEqual(query("search", "--role", "Agent开发"), [])
        self.assertEqual(query("interview", "--gap", "method", "--confirmed-skill", "没用过RAG"), [])
        question = query("interview", "--gap", "verification", "--confirmed-skill", "核对引用")
        self.assertEqual(question["reference"], "AG-EVAL")
        self.assertTrue(question["options"])

    def test_everyday_actions_and_classroom_demos(self):
        for phrase in ("向办公室发请求领纸", "微调海报的行距", "老师在课堂上演示了RAG"):
            for task in ("write", "terms", "stack"):
                with self.subTest(phrase=phrase, task=task):
                    self.assertEqual(query(task, "--confirmed-skill", phrase), [])
        cases = [("向模型发送请求", "STACK-CLIENT"), ("用训练集微调权重", "STACK-TRAIN")]
        for phrase, card_id in cases:
            cards = query("stack", "--confirmed-skill", phrase)
            self.assertIn(card_id, [card["id"] for card in cards])

    def test_role_catalog_and_search_agree_on_aliases(self):
        args = ["--confirmed-skill", "向量检索"]
        for role in ["RAG开发", "AI应用工程师", "AI Agent Intern"]:
            with self.subTest(role=role):
                catalog = query("role-stack", "--role", role)
                self.assertEqual(len(catalog), 5)
                self.assertTrue(all(c["candidate_only"] for c in catalog))
                role_card, = query("search", "--role", role, *args)
                self.assertEqual(role_card["id"], "AG-ROLE")
        self.assertEqual(query("role-stack", "--role", "活动运营"), [])
        self.assertEqual(query("search", "--role", "活动运营", *args), [])


if __name__ == "__main__":
    unittest.main()
