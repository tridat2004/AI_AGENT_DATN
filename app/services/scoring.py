"""Explainable lexical ranking. Scores are suitability signals, not probabilities.
Weights: skills .55, workload .25, similar completed work .15, continuity .05.
No history or skill evidence earns zero rather than an invented proficiency.
"""
import re
import unicodedata
from app.schemas.assignment import RecommendRequest, RecommendResponse, RankedCandidate

ALIASES = {
    'python': ['python'], 'react': ['react', 'reactjs', 'react.js'],
    'javascript': ['javascript', 'js'], 'typescript': ['typescript', 'ts'],
    'java': ['java'], 'sql': ['sql', 'postgresql', 'postgres', 'mysql'],
    'node': ['node', 'nodejs', 'node.js'], 'nestjs': ['nestjs', 'nest.js'],
    'fastapi': ['fastapi'], 'frontend': ['frontend', 'front end', 'giao dien'],
    'backend': ['backend', 'back end', 'phia may chu'],
    'testing': ['testing', 'kiem thu'], 'css': ['css'], 'html': ['html'],
    'docker': ['docker'], 'figma': ['figma'], 'photoshop': ['photoshop'],
}

def normalize(text):
    text = unicodedata.normalize('NFKD', text.lower().replace('\u0111','d'))
    return ' '.join(re.findall(r'[a-z0-9+#]+', ''.join(c for c in text if not unicodedata.combining(c))))

def contains(text, phrase):
    return f' {normalize(phrase)} ' in f' {text} '

def canonical(name):
    value=normalize(name)
    return next((key for key, aliases in ALIASES.items() if value in [normalize(a) for a in aliases]), value)

def task_text(task):
    return normalize(f'{task.title} {task.description or ""}')

def build_recommendation(payload: RecommendRequest) -> RecommendResponse:
    text=task_text(payload.task)
    vocabulary={**ALIASES}
    for candidate in payload.candidates:
        for skill in candidate.skills:
            vocabulary.setdefault(canonical(skill.skillName), [skill.skillName])
    requirements={key for key, aliases in vocabulary.items() if any(contains(text,a) for a in aliases)}
    ranked=[]
    for candidate in payload.candidates:
        levels={}
        for skill in candidate.skills:
            key=canonical(skill.skillName)
            levels[key]=max(levels.get(key,0),skill.levelScore/100)
        matched=requirements & levels.keys()
        skill_score=sum(levels.get(key,0) for key in requirements)/len(requirements) if requirements else 0
        workload=max(0, 1-candidate.openTasksCount/10)
        continuity=float(candidate.isCurrentAssignee)
        target=set(text.split())
        similarities=[]
        for task in candidate.completedTasks:
            other=set(task_text(task).split())
            similarities.append(len(target & other)/len(target | other) if target | other else 0)
        experience=max(similarities,default=0)
        missing=[]
        if not matched: missing.append('skills')
        if not candidate.completedTasks: missing.append('completedTaskHistory')
        if not requirements: missing.append('taskSkillRequirements')
        reason=(f'Matched {len(matched)} of {len(requirements)} identified skill requirements. '
                f'{candidate.openTasksCount} open tasks across active projects. '
                + (f'Similar completed work score: {experience:.0%} from {len(candidate.completedTasks)} recent tasks.'
                   if candidate.completedTasks else 'No completed-task history available.'))
        ranked.append(RankedCandidate(userId=candidate.userId,fullName=candidate.fullName,
            finalScore=round(.55*skill_score+.25*workload+.15*experience+.05*continuity,4),
            reasonText=reason,missingEvidence=missing,scoreBreakdownJson={
                'skillMatch':round(skill_score,4),'workloadScore':round(workload,4),
                'experienceScore':round(experience,4),'continuityScore':continuity}))
    ranked.sort(key=lambda c:(-c.finalScore,c.userId))
    best=ranked[0]
    return RecommendResponse(recommendedUserId=best.userId,finalScore=best.finalScore,
        reasonText=best.reasonText,scoreBreakdownJson=best.scoreBreakdownJson,topCandidates=ranked[:3])
