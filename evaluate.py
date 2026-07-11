"""
evaluate.py
-----------
Runs a set of test questions through the agent and reports pass rate.
"""

from sql_agent import ask

TEST_CASES = [
    {"question": "How many total customers are there?", "expect_contains": "50"},
    {"question": "How many total products are there?", "expect_contains": "30"},
    {"question": "How many orders are pending?", "expect_contains": None},
    {"question": "How many orders are cancelled?", "expect_contains": None},
    {"question": "What is the average price of all products?", "expect_contains": None},
    {"question": "Which category has the most products?", "expect_contains": None},
    {"question": "Show me the total number of order items", "expect_contains": None},
]


def run_eval():
    passed = 0
    total = len(TEST_CASES)

    for i, case in enumerate(TEST_CASES, start=1):
        result = ask(case["question"])
        answer = result["final_answer"]
        expected = case["expect_contains"]

        ok = expected is None or expected.lower() in answer.lower()
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1

        print(f"[{i}/{total}] {status}")
        print(f"  Q: {case['question']}")
        print(f"  A: {answer}")
        if result["retries"] > 0:
            print(f"  (needed {result['retries']} self-correction retries)")
        print()

    print(f"Result: {passed}/{total} passed ({passed / total * 100:.0f}% accuracy)")


if __name__ == "__main__":
    run_eval()
