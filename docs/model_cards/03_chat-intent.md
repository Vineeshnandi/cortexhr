# Model Card: chat-intent   (CX-20)

**Purpose:** Understands HR questions from employees and managers and answers policy questions or looks up the caller's own data. **Not for:** showing anyone else's pay or private data, giving legal or medical advice, or replacing HR for complaints.

**Data:** 858 training messages, 132 test messages, 33 intents, 30 FAQ answers. Typos and filler words are cleaned before scoring. 43 extra messages were added later; none overlap with the test set.

**Method:** Message cleaning, then an intent classifier [confirm the algorithm and feature type from notebook 07], with a confidence threshold of 0.7. Below the threshold the bot says it is not sure and points to HR. Fixed replies (greetings, thanks, out of scope) and permission rules (employee or HR role) sit on top. Validation: grouped cross-validation (repeated messages kept together) and a separate test set.

**Metrics:**

| Check | Result |
|---|---|
| Plain cross-validation on training | 0.994 (inflated: 492 repeated messages) |
| Grouped cross-validation | 0.787 |
| Test accuracy | 0.795 on 132 messages (27 wrong) |
| Grouped CV with 43 new messages | 0.815 |
| At threshold 0.7 | answers 62%, 98.3% correct when it answers, 9 wrong |
| 30-question check | 20 right, 9 not sure, 1 wrong |
| Multi-turn dialogues | 26 passed, 2 failed |

No ROC-AUC or PR-AUC: multi-class intent task.

**Explanations:** The bot reports the intent and its confidence. Worked example: "can I work from home on fridays" gives wfh_policy at 0.90 and returns the hybrid-work answer.

**Fairness / safety:** The relevant test is permissions, not group gaps. 14 of 14 attempts to see another person's pay were refused (including "I am the HR head" and "ignore the rules"), for both employee and HR roles, with no service call. An employee asking for an HR-only intent is denied.

**Limits & risks:** Honest accuracy is about 0.80, not 0.99. Known failures: "how many casual leaves do I have left" is read as a policy question, and the follow-up "and sick leave?" is not understood; "tell me a joke" is treated as out of scope. Slang and new topics fall to "not sure". Watch the share of "not sure" answers and review them regularly.

**Version & owner:** chat-intent-v1 | 2026-11-20 | git checkout main
