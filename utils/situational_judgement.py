"""Data-backed soft-skills situational judgement quiz."""
import json
import os
import random
from typing import Any, Dict, List, Optional


DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "situational_judgement_scenarios.json")


class SituationalQuizError(ValueError):
    pass


def load_scenarios(path: Optional[str] = None) -> Dict[str, Any]:
    with open(path or DATA_PATH, encoding="utf-8") as source:
        data = json.load(source)
    scenarios = data.get("scenarios", [])
    if not scenarios or any(len(q.get("options", [])) < 2 for q in scenarios):
        raise SituationalQuizError("The scenario bank must contain questions with at least two options.")
    return data


def build_quiz(seed: Optional[int] = None, path: Optional[str] = None) -> Dict[str, Any]:
    scenarios = load_scenarios(path)["scenarios"]
    rng = random.Random(seed)
    questions = []
    for q in scenarios:
        options = [{"id": opt["id"], "text": opt["text"]} for opt in q["options"]]
        rng.shuffle(options)
        questions.append({"id": q["id"], "competency": q["competency"], "scenario": q["scenario"], "options": options})
    rng.shuffle(questions)
    return {"questions": questions, "question_count": len(questions)}


def grade_quiz(answers: List[Dict[str, str]], path: Optional[str] = None) -> Dict[str, Any]:
    scenarios = load_scenarios(path)["scenarios"]
    by_id = {q["id"]: q for q in scenarios}
    if not isinstance(answers, list) or not answers:
        raise SituationalQuizError("Answer at least one scenario before submitting.")
    if len({a.get("question_id") for a in answers if isinstance(a, dict)}) != len(answers):
        raise SituationalQuizError("Each question can only be answered once.")
    totals: Dict[str, List[int]] = {}
    results = []
    for answer in answers:
        if not isinstance(answer, dict) or answer.get("question_id") not in by_id:
            raise SituationalQuizError("An answer refers to an unknown scenario.")
        q = by_id[answer["question_id"]]
        selected = next((o for o in q["options"] if o["id"] == answer.get("option_id")), None)
        if not selected:
            raise SituationalQuizError("Select a valid option for each answered scenario.")
        best = max(q["options"], key=lambda o: o["score"])
        bucket = totals.setdefault(q["competency"], [0, 0])
        bucket[0] += selected["score"]
        bucket[1] += max(o["score"] for o in q["options"])
        results.append({"question_id": q["id"], "competency": q["competency"], "selected_text": selected["text"], "score": selected["score"], "best_answer": best["text"], "explanation": q["explanation"], "is_best": selected["id"] == best["id"]})
    summary = {key: {"score": score, "max_score": maximum, "percent": round(score * 100 / maximum) if maximum else 0} for key, (score, maximum) in totals.items()}
    return {"results": results, "competencies": summary, "strengths": [k for k, v in summary.items() if v["percent"] >= 70], "areas_to_improve": [k for k, v in summary.items() if v["percent"] < 70]}
