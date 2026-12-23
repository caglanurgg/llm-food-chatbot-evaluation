import json
from pathlib import Path
from dotenv import load_dotenv
from langfuse import get_client, observe

from app.chatbot_client import send_message

load_dotenv()

DATASET_PATH = Path("datasets/golden_dataset.json")
langfuse = get_client()


@observe(name="deterministic-checks")
def evaluate_response(response: str) -> dict:
    """
    Runs deterministic quality checks and logs scores to the current Langfuse trace.
    """
    # 1. Kontrol: Yanıt boş değil mi? (1 = PASS, 0 = FAIL)
    is_non_empty = 1.0 if response and response.strip() else 0.0
    langfuse.score_current_trace(
        name="non_empty_response",
        value=is_non_empty,
        comment="Yanıt boş mu kontrolü",
    )

    # 2. Kontrol: Yanıt en az 20 karakter mi? (1 = PASS, 0 = FAIL)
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


@observe(name="golden-dataset-scenario")
def run_scenario(case_id: str, prompt: str, category: str):
    response = send_message(prompt)
    scores = evaluate_response(response)

    return {
        "case_id": case_id,
        "category": category,
        "prompt": prompt,
        "response": response,
        "scores": scores,
    }


def main(limit: int = 3):
    with DATASET_PATH.open("r", encoding="utf-8") as f:
        dataset = json.load(f)

    cases = dataset if isinstance(dataset, list) else dataset.get("cases", dataset.get("test_cases", []))

    for i, case in enumerate(cases[:limit], start=1):
        case_id = case.get("id", f"case_{i}")
        category = case.get("category", "general")
        prompt = case.get("prompt") or case.get("input") or case.get("query")

        if not prompt:
            print(f"[{case_id}] Prompt bulunamadı, atlanıyor.")
            continue

        print(f"\n--- [{i}/{limit}] {case_id} ({category}) ---")
        print(f"Prompt: {prompt}")
        result = run_scenario(case_id=case_id, prompt=prompt, category=category)
        print(f"Skorlar: {result['scores']}")
        print(f"Yanıt (ilk 150 karakter): {result['response'][:150]}...")

    langfuse.flush()
    print("\nTüm trace ve skorlar Langfuse'a gönderildi!")


if __name__ == "__main__":
    main(limit=3)