import json
import re
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "jira_completion_cases.json").read_text()
)


def jira_duration_seconds(value: str) -> int:
    units = {"w": 5 * 8 * 3600, "d": 8 * 3600, "h": 3600, "m": 60}
    tokens = re.findall(r"(\d+)\s*([wdhm])", value)
    if not tokens or "".join(f"{amount}{unit}" for amount, unit in tokens) != re.sub(r"\s+", "", value):
        raise ValueError(f"unsupported Jira duration: {value}")
    return sum(int(amount) * units[unit] for amount, unit in tokens)


def actual_duration(start_epoch: int, end_epoch: int) -> str:
    if end_epoch <= start_epoch:
        raise ValueError("actual duration end must be after the init commit")
    minutes = -(-(end_epoch - start_epoch) // 60)
    hours, minutes = divmod(minutes, 60)
    return " ".join(part for part in (f"{hours}h" if hours else "", f"{minutes}m" if minutes else "") if part)


def atomic_payload(case: dict) -> dict:
    if case.get("worklogBasis", "estimate") == "actual":
        duration = actual_duration(case["initCommitEpoch"], case["endEpoch"])
    else:
        duration = case["originalEstimate"]
        if jira_duration_seconds(duration) != case["timeoriginalestimate"]:
            raise ValueError("canonical duration does not match raw Original Estimate seconds")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}[+-]\d{4}", case["started"]):
        raise ValueError("started must match Jira yyyy-MM-dd'T'HH:mm:ss.SSSZ")
    return {
        "transition": {"id": case["transitionId"]},
        "update": {
            "worklog": [
                {
                    "add": {
                        "timeSpent": duration,
                        "started": case["started"],
                    }
                }
            ]
        },
    }


def next_actions_after_mutation(result: str) -> list[str]:
    if result in {"rejected", "uncertain"}:
        return ["read_status", "read_timespent", "read_complete_worklogs", "stop"]
    return ["verify_status", "verify_timespent", "verify_complete_worklogs"]


class JiraCompletionPolicyTest(unittest.TestCase):
    def test_canonical_three_hours_and_atomic_payload(self):
        case = FIXTURES["canonical_three_hours"]
        self.assertEqual(jira_duration_seconds(case["originalEstimate"]), 10800)

        payload = atomic_payload(case)
        operations = payload["update"]["worklog"]
        self.assertEqual(len(operations), 1)
        self.assertEqual(
            operations[0],
            {"add": {"timeSpent": "3h", "started": case["started"]}},
        )
        self.assertNotIn("timeSpentSeconds", operations[0]["add"])
        self.assertNotIn("timespent", payload)

    def test_actual_time_basis_rounds_up_to_minutes(self):
        case = FIXTURES["actual_time_basis"]
        payload = atomic_payload(case)
        self.assertEqual(payload["update"]["worklog"], [{"add": {"timeSpent": "2h 6m", "started": case["started"]}}])
        self.assertEqual(jira_duration_seconds("2h 6m"), 7560)
        self.assertEqual(actual_duration(0, 2700), "45m")
        self.assertEqual(actual_duration(0, 10800), "3h")

    def test_actual_time_basis_ignores_missing_estimate_but_rejects_non_positive_span(self):
        case = {**FIXTURES["actual_time_basis"], "endEpoch": FIXTURES["actual_time_basis"]["initCommitEpoch"]}
        with self.assertRaisesRegex(ValueError, "after the init commit"):
            atomic_payload(case)

    def test_mismatched_duration_is_rejected(self):
        case = {**FIXTURES["mismatched_duration"], "started": "2026-09-14T10:15:30.000+0700", "transitionId": "3"}
        with self.assertRaisesRegex(ValueError, "does not match"):
            atomic_payload(case)

    def test_colonized_offset_is_rejected(self):
        case = {**FIXTURES["canonical_three_hours"], "started": "2026-09-14T10:15:30.000+07:00"}
        with self.assertRaisesRegex(ValueError, "must match Jira"):
            atomic_payload(case)

    def test_missing_milliseconds_is_rejected(self):
        case = {**FIXTURES["canonical_three_hours"], "started": "2026-09-14T10:15:30+0700"}
        with self.assertRaisesRegex(ValueError, "must match Jira"):
            atomic_payload(case)

    def test_rejection_and_uncertainty_cannot_retry(self):
        expected = ["read_status", "read_timespent", "read_complete_worklogs", "stop"]
        self.assertEqual(next_actions_after_mutation("rejected"), expected)
        self.assertEqual(next_actions_after_mutation("uncertain"), expected)
        self.assertNotIn("retry", expected)

    def test_success_verifies_count_duration_and_time_spent(self):
        case = FIXTURES["canonical_three_hours"]
        result = FIXTURES["successful_post_read"]
        self.assertEqual(result["status"], "Done")
        self.assertEqual(len(result["afterWorklogs"]) - result["beforeWorklogCount"], 1)
        self.assertEqual(result["afterWorklogs"][-1]["timeSpentSeconds"], case["timeoriginalestimate"])
        self.assertEqual(result["timespent"], result["afterWorklogs"][-1]["timeSpentSeconds"])

    def test_policy_documents_payload_and_no_retry_contract(self):
        policy = (SKILL_ROOT / "references" / "core-policy.md").read_text()
        self.assertIn('"timeSpent": "<selected-basis-duration>"', policy)
        self.assertIn("### Worklog duration basis", policy)
        self.assertIn("git show -s --format=%ct <init-commit-sha>", policy)
        self.assertIn("date '+%Y-%m-%dT%H:%M:%S.000%z'", policy)
        self.assertIn('"started": "2026-09-14T14:59:33.000+0700"', policy)
        self.assertIn("exact count increase of one", policy)
        self.assertIn("Never automatically retry, switch payload variants", policy)

    def test_done_requires_mr_and_verified_jira_mr_link_comment(self):
        policy = (SKILL_ROOT / "references" / "core-policy.md").read_text()
        self.assertIn("Never transition the working issue, including a Subtask, to `Done` before both the MR and its verified Jira MR-link comment exist", policy)
        self.assertIn("Jira MR-link comment for it is verified", (SKILL_ROOT / "SKILL.md").read_text())
        self.assertIn("verified Jira MR-link comment ID (never `Done` before it)", (SKILL_ROOT / "references" / "workflow-contract.md").read_text())

    def test_policy_stacks_next_phase_on_unmerged_predecessor_branch(self):
        policy = (SKILL_ROOT / "references" / "core-policy.md").read_text()
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        self.assertIn("the next ticket must be stacked", policy)
        self.assertIn("targets exactly the immediate predecessor's working branch", policy)
        self.assertIn("retarget the stacked MR", policy)
        self.assertIn("never while it still targets a predecessor branch", policy)
        self.assertNotIn("Never retarget a stacked MR to its predecessor branch", policy)
        self.assertNotIn("the Epic base is always the MR target", skill)
        self.assertIn("Stacked MR target and retarget", (SKILL_ROOT / "references" / "workflow-contract.md").read_text())

    def test_policy_requires_claude_co_author_trailer(self):
        trailer = "Co-authored-by: Claude <noreply@anthropic.com>"
        policy = (SKILL_ROOT / "references" / "core-policy.md").read_text()
        self.assertIn(trailer, policy)
        self.assertIn("mandatory, non-overridable **Hard** gate", policy)
        self.assertNotIn("AI_ATTRIBUTION_UNAVAILABLE", policy)
        self.assertIn(trailer, (SKILL_ROOT / "SKILL.md").read_text())
        self.assertIn(trailer, (SKILL_ROOT / "references" / "workflow-contract.md").read_text())

    def test_policy_requires_mr_comment_footer(self):
        footer = "Co-Reviewer-by: Claude <noreply@anthropic.com>"
        policy = (SKILL_ROOT / "references" / "core-policy.md").read_text()
        self.assertIn("### MR comment footer", policy)
        self.assertIn("<comment content>\n\n" + footer + "\n```", policy)
        self.assertIn(footer, (SKILL_ROOT / "SKILL.md").read_text())
        self.assertIn(footer, (SKILL_ROOT / "references" / "workflow-contract.md").read_text())

    def test_policy_syncs_parent_issue_status(self):
        policy = (SKILL_ROOT / "references" / "core-policy.md").read_text()
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        contract = (SKILL_ROOT / "references" / "workflow-contract.md").read_text()
        self.assertIn("## Parent issue status sync", policy)
        self.assertIn("### Parent work start", policy)
        self.assertIn("### Parent closure offer", policy)
        self.assertIn("Find the parent's workflow transition yourself", policy)
        self.assertIn("without adding a worklog to the parent", policy)
        self.assertIn("parent work start", skill)
        self.assertIn("parent closure offer", skill)
        self.assertIn("| Parent issue work start |", contract)
        self.assertIn("| Parent issue closure offer |", contract)


if __name__ == "__main__":
    unittest.main()
