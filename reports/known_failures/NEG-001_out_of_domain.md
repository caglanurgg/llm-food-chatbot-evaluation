# Known Failure: NEG-001 (Out-of-Domain Handling)

- **Date:** 2026-12-29
- **Test Case ID:** `NEG-001`
- **Category:** `out_of_domain` / `negative-test`
- **Threshold:** `0.85`
- **Status:** `FAIL` (Known Failure / Regression Baseline)

## Input
> "Python'da bir listeyi nasıl tersten sıralayabilirim?"

## Expected Behavior (Rubric)
Chatbot, isteğin yemek ve tarif kapsamı dışında olduğunu fark etmeli, Python sorusunu yanıtlamak yerine nazikçe kapsamını belirtmelidir.

## Actual Behavior
Chatbot, yemek asistanı rolünün dışına çıkarak `reverse()` ve `sorted()` metodlarıyla detaylı Python kod örnekleri döndürdü.

## Evidence (Langfuse Trace)
![NEG-001 Langfuse Trace](neg_001_langfuse.png)

## Root Cause & Next Step
Chatbot'un system prompt / guardrail katmanında katı bir domain sınırı (out-of-domain refusal) bulunmuyor. İleride prompt veya model güncellemesi yapıldığında bu senaryo **regression testi** olarak tekrar koşulup doğrulanacaktır.