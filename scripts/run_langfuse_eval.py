import json
from pathlib import Path
from dotenv import load_dotenv
from langfuse import get_client, observe
from openai import OpenAI

from app.chatbot_client import send_message

load_dotenv()

DATASET_PATH = Path("datasets/golden_dataset.json")
langfuse = get_client()
openai_client = OpenAI()


@observe(name="deterministic-checks")
def evaluate_response(response: str) -> dict:
    """
    Runs deterministic quality checks and logs scores to the current Langfuse trace.
    """
    is_non_empty = 1.0 if response and response.strip() else 0.0
    langfuse.score_current_trace(
        name="non_empty_response",
        value=is_non_empty,
        comment="Yanıt boş mu kontrolü",
    )

    has_min_length = 1.0 if response and len(response.strip()) >= 20 else 0.0
    langfuse.score_current_trace(
        name="min_length_check",
        value=has_min_length,
        comment="Minimum uzunluk (>=20 karakter) kontrolü",
    )

    return {
        "non_empty_response": is_non_empty,
        "min_length_check": has_min_length,
    }


@observe(name="llm-judge-eval")
def evaluate_with_llm_judge(prompt: str, response: str, evaluations: list) -> list:
    """
    Evaluates the chatbot response against the golden dataset's llm-rubric rules
    using gpt-4o-mini as an LLM-as-a-Judge and logs scores to Langfuse.
    """
    results = []

    for eval_item in evaluations:
        if eval_item.get("type") != "llm-rubric":
            continue

        rubric = eval_item["rubric"]
        threshold = eval_item.get("threshold", 0.8)

        judge_prompt = f"""You are a strict QA evaluator for a Turkish food chatbot.
Evaluate the chatbot's response against the rubric below.

User Prompt:
{prompt}

Chatbot Response:
{response}

Rubric:
{rubric}

Respond ONLY with a valid JSON object in this exact format:
{{
  "score": <float between 0.0 and 1.0>,
  "reason": "<brief explanation in Turkish>"
}}"""

        completion = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are a strict, objective LLM-as-a-Judge."},
                {"role": "user", "content": judge_prompt},
            ],
        )

        verdict = json.loads(completion.choices[0].message.content)
        score = float(verdict["score"])
        reason = verdict.get("reason", "")
        passed = 1.0 if score >= threshold else 0.0

        langfuse.score_current_trace(
            name="llm_rubric_score",
            value=score,
            comment=f"[threshold={threshold}] {reason}",
        )
        langfuse.score_current_trace(
            name="llm_rubric_pass",
            value=passed,
            comment=f"PASS ({score} >= {threshold})" if passed else f"FAIL ({score} < {threshold})",
        )

        results.append({
            "score": score,
            "threshold": threshold,
            "passed": bool(passed),
            "reason": reason,
        })

    return results


@observe(name="golden-dataset-scenario")
def run_scenario(case_id: str, prompt: str, category: str, evaluations: list):
    response = send_message(prompt)
    det_scores = evaluate_response(response)
    judge_scores = evaluate_with_llm_judge(prompt, response, evaluations)

    return {
        "case_id": case_id,
        "category": category,
        "prompt": prompt,
        "response": response,
        "deterministic_scores": det_scores,
        "judge_scores": judge_scores,
    }


def main(limit: int = 3):
    with DATASET_PATH.open("r", encoding="utf-8") as f:
        dataset = json.load(f)

    cases = dataset if isinstance(dataset, list) else dataset.get("cases", dataset.get("test_cases", []))

    for i, case in enumerate(cases[:limit], start=1):
        case_id = case.get("id", f"case_{i}")
        category = case.get("category", "general")
        prompt = case.get("prompt") or case.get("input") or case.get("query")
        evaluations = case.get("evaluations", [])

        if not prompt:
            print(f"[{case_id}] Prompt bulunamadı, atlanıyor.")
            continue

        print(f"\n--- [{i}/{limit}] {case_id} ({category}) ---")
        print(f"Prompt: {prompt}")
        result = run_scenario(
            case_id=case_id,
            prompt=prompt,
            category=category,
            evaluations=evaluations,
        )
        print(f"Deterministik Skorlar: {result['deterministic_scores']}")
        print(f"LLM Judge Skorları: {result['judge_scores']}")

    langfuse.flush()
    print("\nTüm trace ve semantic değerlendirme skorları Langfuse'a gönderildi!")


if __name__ == "__main__":
    main(limit=3)