# RAG Assistant Evaluation Report

## Evaluation Summary

The RAG assistant was tested using the 15 questions provided in the assessment.

| Evaluation Result | Number   |
|-------------------|----------|
| Correct answers   |     11   |
| Correct refusals  |     3    |
| Failures          |     1    |
| Total questions   |     15   |

## Failure Analysis

**Question 11**:The assistant incorrectly refused to answer a question about a domestic hotel costing NGN 70,000 per night. The policy documents contain a domestic hotel limit of NGN 80,000 per night, but the assistant failed to retrieve the relevant information.

## Conclusion

The assistant correctly answered 11 questions and correctly refused 3 questions where the policy documents did not contain the requested information. It failed on 1 question due to a retrieval issue.