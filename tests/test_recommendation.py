import unittest
from pydantic import ValidationError
from app.schemas.assignment import RecommendRequest, RecommendResponse
from app.services.scoring import build_recommendation

def request(title='Build Python API', candidates=None):
    return RecommendRequest(task=dict(id='t', title=title, taskType='Task', priority='High'), candidates=candidates or [candidate('a')])
def candidate(id, skills=None, **kw):
    return dict(userId=id, fullName=id, email='a@example.test', role='member', skills=skills or [], **kw)
def skill(name, score=100):
    return dict(skillName=name, levelScore=score)

class RecommendationTests(unittest.TestCase):
    def test_unrelated_skills_get_no_bonus(self):
        result=build_recommendation(request(candidates=[candidate('a',[skill('Photoshop')])]))
        self.assertEqual(result.topCandidates[0].scoreBreakdownJson['skillMatch'],0)
        self.assertIn('skills', result.topCandidates[0].missingEvidence)
    def test_coverage_and_exact_words(self):
        partial=build_recommendation(request('Python React', [candidate('a',[skill('Python')])]))
        full=build_recommendation(request('Python React', [candidate('a',[skill('Python'),skill('React')])]))
        self.assertLess(partial.finalScore,full.finalScore)
        java=build_recommendation(request('JavaScript', [candidate('a',[skill('Java')])]))
        self.assertEqual(java.topCandidates[0].scoreBreakdownJson['skillMatch'],0)
    def test_ties_are_stable(self):
        self.assertEqual(build_recommendation(request(candidates=[candidate('z'),candidate('a')])).recommendedUserId,'a')
    def test_real_history_adds_evidence(self):
        result=build_recommendation(request(candidates=[candidate('a'),candidate('b',completedTasks=[dict(title='Build Python API',taskType='Task')])]))
        self.assertEqual(result.recommendedUserId,'b')
        self.assertGreater(result.topCandidates[0].scoreBreakdownJson['experienceScore'],0)
    def test_invalid_input(self):
        for values in [[],[candidate('a'),candidate('a')],[candidate('a',openTasksCount=-1)]]:
            with self.assertRaises(ValidationError):
                RecommendRequest(task=dict(id='t',title='X',taskType='Task',priority='High'),candidates=values)
    def test_nan_response_rejected(self):
        with self.assertRaises(ValidationError):
            RecommendResponse(recommendedUserId='a',finalScore=float('nan'),reasonText='x',topCandidates=[])
    def test_vietnamese_alias(self):
        result=build_recommendation(request('Xay dung giao dien', [candidate('a',[skill('Frontend')])]))
        self.assertGreater(result.topCandidates[0].scoreBreakdownJson['skillMatch'],0)

class RankingEvaluationTests(unittest.TestCase):
    def test_labeled_fixtures(self):
        fixtures = [
            ('Python API', [candidate('python',[skill('Python',90)]), candidate('design',[skill('Figma')])], 'python'),
            ('React SQL', [candidate('partial',[skill('React')]),candidate('full',[skill('React',85),skill('PostgreSQL',85)])], 'full'),
            ('Build API', [candidate('busy',openTasksCount=20),candidate('free',openTasksCount=0)], 'free'),
            ('Xay dung giao dien', [candidate('backend',[skill('Backend')]),candidate('frontend',[skill('Front end')])], 'frontend'),
        ]
        for title, candidates, expected in fixtures:
            with self.subTest(title=title):
                result=build_recommendation(request(title,candidates))
                self.assertEqual(result.recommendedUserId,expected)
                self.assertIn(expected,[c.userId for c in result.topCandidates])
    def test_accented_vietnamese_and_multiword(self):
        result=build_recommendation(request('X\u00e2y d\u1ef1ng giao di\u1ec7n', [candidate('a',[skill('Front end')])]))
        self.assertGreater(result.topCandidates[0].scoreBreakdownJson['skillMatch'],0)
    def test_empty_candidates_http_validation(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.api.routes.recommend import router
        app=FastAPI();app.include_router(router)
        response=TestClient(app).post('/api/v1/recommend',json=dict(task=dict(id='t',title='x',taskType='Task',priority='High'),candidates=[]))
        self.assertEqual(response.status_code,422)
