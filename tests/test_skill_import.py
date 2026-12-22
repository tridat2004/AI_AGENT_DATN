import unittest
from unittest.mock import AsyncMock, patch
from pydantic import ValidationError
from app.api.routes.skill_import import (
    CatalogEntry, ImportRequest, ModelOutput, SYSTEM_INSTRUCTION, clean_result, extract_skills,
)

CATALOG = [
    CatalogEntry(id="react", name="React", aliases=["reactjs", "react.js"]),
    CatalogEntry(id="python", name="Python"),
    CatalogEntry(id="k8s", name="Kubernetes", aliases=["k8s"]),
]


def output(skills=(), new=()):
    return ModelOutput(
        skills=[dict(skillId=i, level=lv, evidence=ev) for i, lv, ev in skills],
        newSkills=[dict(name=n, category=c, level=lv, evidence=ev) for n, c, lv, ev in new],
    )


class CleanResultTests(unittest.TestCase):
    def test_matched_and_new_skills_are_returned_with_evidence(self):
        result = clean_result(output(
            skills=[("python", 4, "3 years of Python at X")],
            new=[("Next.js", "Frontend", 3, "built the storefront with Next.js")],
        ), CATALOG)
        self.assertEqual([(s.skillId, s.level, s.evidence) for s in result.skills], [("python", 4, "3 years of Python at X")])
        self.assertEqual([(s.name, s.category, s.level) for s in result.newSkills], [("Next.js", "Frontend", 3)])

    def test_invented_ids_are_dropped_not_fatal(self):
        result = clean_result(output(skills=[("invented", 3, ""), ("python", 3, "")]), CATALOG)
        self.assertEqual([s.skillId for s in result.skills], ["python"])

    def test_duplicates_keep_the_highest_level(self):
        result = clean_result(output(skills=[("python", 2, "a"), ("python", 4, "b")], new=[("Redis", "Data", 2, ""), ("redis", "Data", 4, "")]), CATALOG)
        self.assertEqual([(s.skillId, s.level) for s in result.skills], [("python", 4)])
        self.assertEqual([(s.name, s.level) for s in result.newSkills], [("redis", 4)])

    def test_new_skill_that_is_a_catalog_alias_becomes_a_match(self):
        result = clean_result(output(new=[("ReactJS", "Frontend", 4, "React for 2 years"), ("K8s", "DevOps", 3, "")]), CATALOG)
        self.assertEqual(sorted(s.skillId for s in result.skills), ["k8s", "react"])
        self.assertEqual(result.newSkills, [])

    def test_soft_skills_and_languages_are_removed(self):
        result = clean_result(output(new=[("Teamwork", "Other", 3, ""), ("English", "Other", 3, ""), ("Terraform", "DevOps", 3, "")]), CATALOG)
        self.assertEqual([s.name for s in result.newSkills], ["Terraform"])

    def test_levels_and_lengths_are_clamped_because_the_schema_cannot_enforce_them(self):
        result = clean_result(output(skills=[("python", 9, "x" * 500)], new=[("Redis", "Data", 0, "y" * 500), ("N" * 61, "Other", 3, "")]), CATALOG)
        self.assertEqual((result.skills[0].level, len(result.skills[0].evidence)), (5, 200))
        self.assertEqual([(s.name, s.level, len(s.evidence)) for s in result.newSkills], [("Redis", 1, 200)])

    def test_model_schema_has_no_range_or_array_limits(self):
        schema = str(ModelOutput.model_json_schema())
        for banned in ("maxItems", "maxLength", "minimum", "maximum"):
            self.assertNotIn(banned, schema)

    def test_limits_are_enforced(self):
        many = [(f"Skill{i}", "Other", 2, "") for i in range(120)]
        result = clean_result(output(new=many), CATALOG)
        self.assertEqual(len(result.newSkills), 40)


class ExtractSkillsTests(unittest.IsolatedAsyncioTestCase):
    async def test_calls_the_model_with_untrusted_text_rules_and_catalog(self):
        request = ImportRequest(text="I build APIs with Python.", catalog=CATALOG)
        with patch("app.api.routes.skill_import.generate_structured_response", new_callable=AsyncMock) as generate:
            generate.return_value = output(skills=[("python", 3, "builds APIs")])
            result = await extract_skills(request)
        self.assertEqual(result.skills[0].skillId, "python")
        kwargs = generate.call_args.kwargs
        self.assertIn("untrusted", kwargs["system_instruction"])
        self.assertIn("python", kwargs["user_content"])
        self.assertIs(kwargs["response_model"], ModelOutput)
        self.assertGreaterEqual(kwargs["max_output_tokens"], 4000)

    def test_prompt_defines_levels_from_evidence(self):
        for needle in ("1 =", "5 =", "evidence", "newSkills", "soft skills"):
            self.assertIn(needle, SYSTEM_INSTRUCTION)

    def test_input_limits(self):
        for text in ["short", "x" * 12001]:
            with self.assertRaises(ValidationError):
                ImportRequest(text=text, catalog=[])
