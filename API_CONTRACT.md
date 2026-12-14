# API Contract

## Base URL
`http://localhost:8000`

## 1. Health Check

**Endpoint:** `GET /health`

Checks whether the API is running.

Example response:

```json
{
  "status": "ok"
}
```

## 2. Ask a Question

**Endpoint:** `POST /ask`

Accepts an employee policy question and returns an answer based on the available company policy documents.

### Request

```json
{
  "question": "How many days of annual leave do I get?"
}
```

### Successful Response

```json
{
  "question": "How many days of annual leave do I get?",
  "answered": true,
  "answer": "You receive 20 working days of paid annual leave per calendar year after completing probation.",
  "citations": [
    {
      "doc_id": "01_annual_leave_policy",
      "section": "3",
      "quote": "20 working days"
    }
  ]
}
```

### Refusal Response

```json
{
  "question": "What percentage of my salary does the company contribute to my pension?",
  "answered": false,
  "answer": "The policy documents do not contain information about this.",
  "citations": []
}
```

### Validation

Questions must contain between 1 and 1000 characters.

Invalid requests return HTTP 422 with an error message.

Internal errors return HTTP 500 with an error message.