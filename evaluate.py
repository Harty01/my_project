
import csv
import requests

API_URL = "http://127.0.0.1:8000/ask"

results = []

with open("test_questions.csv", "r", encoding="utf-8") as file:
    reader = csv.DictReader(file)

    for row in reader:
        question = row["question"]

        try:
            response = requests.post(
                API_URL,
                json={"question": question},
                timeout=120
            )

            data = response.json()

            results.append({
                "id": row["id"],
                "question": question,
                "answered": str(data.get("answered", False)).lower(),
                "answer": data.get("answer", ""),
                "citations": ";".join(
                    f"{c['doc_id']}#{c['section']}"
                    for c in data.get("citations", [])
                ),
                "outcome": "",
                "notes": ""
            })

            print(f"Completed question {row['id']}")

        except Exception as error:
            print(f"Error on question {row['id']}: {error}")

with open("results.csv", "w", newline="", encoding="utf-8") as file:
    columns = [
        "id", "question", "answered", "answer",
        "citations", "outcome", "notes"
    ]

    writer = csv.DictWriter(file, fieldnames=columns)
    writer.writeheader()
    writer.writerows(results)

print(f"\nEvaluation completed: {len(results)} questions processed.")
print("Results saved to results.csv")
