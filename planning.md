# Provenance Guard: AI Detection System - Planning & Specification

## Executive Summary

Provenance Guard is an AI detection system designed to help platforms identify potentially AI-generated content while providing transparency to users and a fair appeals process for creators. The system uses a multi-signal detection pipeline combined with meaningful confidence scoring and user-facing transparency labels.

---

## 1. Detection Signals

### Overview
The system uses two complementary detection signals to classify content:
1. **LLM-Based Semantic Assessment** - analyzes content semantics via Groq API
2. **Stylometric Feature Analysis** - analyzes text statistics and patterns

### Signal 1: LLM-Based Semantic Assessment

**What it measures:**
- Semantic patterns: word choice repetition, clichéd phrases, formula structure
- Language coherence: naturalness of transitions, consistency of tone
- Formality and register: degree of formal vs. casual language
- Inconsistency markers: unusual gaps or jumps in reasoning

**Implementation:**
- Send text to Groq API with structured prompt
- Prompt asks LLM to assess likelihood of AI authorship on 0-100 scale
- Prompt identifies specific patterns that suggest AI (e.g., "The relationship between X and Y is complex and multifaceted")
- Returns raw score and reasoning

**Output format:**
```json
{
  "score": 0.78,
  "reasoning": "Text contains 5 clichéd phrases typical of AI output...",
  "patterns_detected": ["formal_register", "repetitive_structure", "transitional_clichés"]
}
```

**Why it differs between human and AI:**
- AI often uses predictable semantic patterns and formal register
- AI avoids genuine inconsistencies and natural tangents humans take
- AI converges on "safe" language and transitions

**Blind spots:**
- Highly polished human academic/technical writing can score high for AI
- Very casual or creative AI-generated text can score low
- Prompt-engineered outputs specifically designed to avoid patterns are undetected
- Model bias: Groq LLM may have its own preferences

**Strength against:**
- Long-form content where patterns accumulate
- Formulaic content (marketing copy, academic abstracts)
- Content with repetitive structure

---

### Signal 2: Stylometric Feature Analysis

**What it measures:**
Statistical properties of text:
- **Sentence Length Variance**: standard deviation of sentence lengths (AI more uniform)
- **Type-Token Ratio (TTR)**: vocabulary diversity (humans more variable)
- **Punctuation Entropy**: diversity of punctuation use
- **Passive Voice Ratio**: percentage of passive constructions
- **Average Word Length**: mean character length per word
- **Word Frequency Distribution**: entropy of word frequencies

**Implementation:**
- Parse text into sentences and words
- Compute 6 stylometric metrics
- Normalize each to 0-1 scale (0 = human-like, 1 = AI-like)
- Average into single signal score

**Output format:**
```json
{
  "score": 0.72,
  "metrics": {
    "sentence_length_variance": 0.35,
    "type_token_ratio": 0.68,
    "punctuation_entropy": 0.52,
    "passive_voice_ratio": 0.81,
    "avg_word_length": 0.59,
    "word_frequency_entropy": 0.71
  }
}
```

**Why it differs between human and AI:**
- AI produces more uniform text (lower variance in sentence length)
- AI uses more passive constructions and formal vocabulary
- Human writing is naturally irregular and conversational

**Blind spots:**
- Cannot distinguish semantic meaning (e.g., whether content is technically correct)
- Penalizes legitimate formal/technical writing (academic papers, legal documents)
- Cannot detect well-crafted adversarial AI that matches human distributions
- Short text (< 100 words) produces unreliable metrics

**Strength against:**
- Content where author has consistent style
- Longer texts where patterns accumulate
- Casual/conversational writing

---

### Signal Combination Logic

Both signals score content 0-1 (0 = human, 1 = AI).

**Combination method:**
```
final_score = (signal1_score * 0.5) + (signal2_score * 0.5)
```

Equal weighting reflects that each signal has similar reliability. In production, weights could be adjusted based on validation data.

---

## 2. Confidence Scoring & Uncertainty Representation

### Confidence Score Definition
The final confidence score (0-1) represents the system's certainty that content is AI-generated.
- **0.0-0.33**: Likely Human (95%+ confidence in human authorship)
- **0.33-0.67**: Uncertain (significant probability of either, cannot classify confidently)
- **0.67-1.0**: Likely AI (95%+ confidence in AI authorship)

### Uncertainty Handling

**Why 0.6 is meaningfully different from 0.95:**

A score of 0.60 means:
- Both signals are present but conflicting or weak
- System cannot make high-confidence call
- Label explicitly communicates uncertainty to user
- Appeal process is encouraged

A score of 0.95 means:
- Both signals strongly agree
- Pattern is unmistakable
- Label is confident but not dismissive of appeals

**Threshold Philosophy:**
- **0.33 boundary**: Marks transition from "human-like" to "mixed signals"
  - Calibrated so that clear human text (multiple authors, conversational) scores < 0.30
  - Borderline academic/formal human writing: 0.35-0.50
- **0.67 boundary**: Marks transition from "mixed signals" to "AI-like"
  - Clear AI output consistently scores > 0.70
  - Well-crafted adversarial AI may score 0.55-0.65 (stays uncertain)

### Calibration Strategy
- Validate against known human samples (diversity: casual, formal, non-native, creative)
- Validate against known AI samples (diversity: Groq, GPT, Claude, different prompts)
- Adjust weights/thresholds if false positive rate on humans exceeds 5%
- Log all submissions to tune over time

### Mappings and Thresholds
```
Score Range      | Label Category  | Confidence Level
0.00 - 0.33      | Likely Human    | High
0.33 - 0.40      | Likely Human    | Medium (getting uncertain)
0.40 - 0.60      | Uncertain       | Low
0.60 - 0.67      | Likely AI       | Medium (getting certain)
0.67 - 1.00      | Likely AI       | High
```

---

## 3. Transparency Label Design

### Design Principles
1. **Plain language**: Avoid technical jargon; write for general audience
2. **Confidence-aware**: Same label regardless of score is unhelpful
3. **Appeal-friendly**: Make it clear that appeals are possible and fair
4. **Neutral tone**: Don't assume user agrees with result

### Three Label Variants

#### Variant 1: High-Confidence Human (Score: 0.00-0.33)
```
✓ Likely Human-Written

This content shows strong indicators of human authorship based on our analysis. 
If you believe this classification is incorrect, you can submit an appeal.
```

**When shown:** Score clearly indicates human writing (e.g., 0.15, 0.28)

**Tone:** Reassuring, low-key confirmation

---

#### Variant 2: Uncertain (Score: 0.33-0.67)
```
⚠ Cannot Determine Authorship

Our analysis shows mixed signals — this content has characteristics of both 
human and AI writing. We cannot confidently classify this content. If you are 
the creator and believe our analysis is incorrect, please submit an appeal 
with your reasoning.
```

**When shown:** Score is in the middle range (e.g., 0.45, 0.55, 0.62)

**Tone:** Neutral, inviting appeal, acknowledges system limitation

---

#### Variant 3: High-Confidence AI (Score: 0.67-1.0)
```
⚠ Likely AI-Generated

This content shows strong indicators of AI generation based on our analysis. 
This does not necessarily mean the content is poor quality or misleading, but 
readers should know its likely origin. If you believe this classification is 
incorrect and you are the original author, submit an appeal with your evidence.
```

**When shown:** Score clearly indicates AI writing (e.g., 0.72, 0.85, 0.95)

**Tone:** Direct but not accusatory, leaves room for appeal

---

### Label Behavior

- **All labels** include a link/option to submit an appeal
- **Labels are contextual**: The exact text changes based on confidence score to reflect uncertainty
- **No label is binary**: Even high-confidence labels acknowledge the appeal possibility
- **Visual indicators** (checkmark for human, warning symbol for uncertain/AI) help at a glance

---

## 4. Appeals Workflow

### Appeal Flow Overview
```
Creator disputes classification 
  ↓
Submits appeal with reasoning + content_id
  ↓
System marks content as "under_review"
  ↓
Appeal logged in audit trail with original decision
  ↓
Creator receives confirmation
  ↓
(Optional: Human review or re-evaluation)
```

### Who Can Appeal
- The creator (identified by `creator_id`) who submitted the content
- **Note:** Current implementation does not verify creator identity. In production, would require auth.

### Appeal Submission
**Endpoint:** `POST /appeal`

**Required fields:**
- `content_id`: ID of the disputed content (from submission response)
- `creator_reasoning`: Creator's explanation (min 10 chars, max 5000 chars)
  - Examples: "I wrote this myself.", "I am a non-native speaker.", "This is based on my personal experience."

**Optional fields:**
- `creator_email`: For follow-up (not implemented in MVP)

### System Behavior on Appeal Receipt
1. **Lookup** the original submission by `content_id`
2. **Update status** from "classified" to "under_review"
3. **Log entry** captures:
   - `appeal_timestamp`
   - `appeal_reasoning`
   - Original `attribution` and `confidence` scores
   - Original signal scores
   - Reference to original decision
4. **Return response** with `status: "appeal_received"` and confirmation

### Audit Log Representation
Original submission entry:
```json
{
  "content_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-04-01T10:00:00.000Z",
  "creator_id": "user-123",
  "attribution": "likely_ai",
  "confidence": 0.78,
  "signal_1_score": 0.81,
  "signal_2_score": 0.75,
  "status": "classified",
  "action": "submit"
}
```

Updated after appeal:
```json
{
  "content_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-04-01T10:15:30.000Z",
  "creator_id": "user-123",
  "appeal_reasoning": "I wrote this myself. I'm an ESL speaker and I write formally.",
  "status": "under_review",
  "action": "appeal",
  "original_attribution": "likely_ai",
  "original_confidence": 0.78
}
```

### What Happens Next (Out of Scope)
- Automated re-classification: NOT implemented in MVP
- Human review: NOT implemented in MVP
- Appeals queue interface: NOT implemented in MVP
- Appeals resolution/closure: NOT implemented in MVP

**Note:** The system logs the appeal but does not auto-resolve it. In production, this would feed into a human review workflow.

---

## 5. Anticipated Edge Cases

### Edge Case 1: Non-Native English Speaker Writing Formally
**Scenario:** ESL speaker writes academic paper on technical topic. Paper is well-structured and uses formal vocabulary consistently.

**Problem:** Stylometric signals may flag this as AI-generated (high sentence consistency, formal register, passive voice), even though it's human-written.

**System behavior:** Both signals score high (e.g., 0.65-0.75). Final score: ~0.70 (Likely AI).

**Outcome:** Label shows "Likely AI-Generated" but appeals mechanism allows creator to contest with evidence of English proficiency or the text itself.

**Mitigation:** Appeals workflow is essential. System cannot distinguish ESL from AI without additional context.

---

### Edge Case 2: Heavily Edited Human Writing
**Scenario:** Writer extensively edits their draft, smoothing out rough patches, regularizing sentence structure, and tightening prose.

**Problem:** Editing process removes natural irregularities that signal 2 uses to identify human writing. Polished text has lower sentence length variance and higher passive voice ratio.

**System behavior:** Stylometric signal scores high for AI (0.70+). LLM signal may score lower if semantic patterns still show humanness (0.45). Combined: ~0.58 (Uncertain).

**Outcome:** Label shows "Cannot Determine Authorship" and encourages appeal. This is actually correct behavior — system appropriately reflects uncertainty.

**Mitigation:** None needed; system works as intended.

---

### Edge Case 3: Adversarial AI (Engineered to Evade Detection)
**Scenario:** AI output explicitly prompt-engineered to mimic human patterns: short sentences, typos, casual language, irregular structure.

**Problem:** AI intentionally designed to score low on both signals.

**System behavior:** Signal 1 (LLM) may recognize semantic patterns still present. Signal 2 (stylometrics) will score low due to engineered patterns. Combined: ~0.40-0.55 (Uncertain).

**Outcome:** Label shows "Cannot Determine Authorship." System cannot distinguish this from genuine edge cases (ESL speaker, casual human writing).

**Mitigation:** This is a fundamental limitation. Detection systems and evasion techniques are in arms race. Acknowledge in README.

---

### Edge Case 4: Very Short Text
**Scenario:** Submission is < 50 words (e.g., "The project deadline is Friday at 5 PM. Please send updates by Thursday.").

**Problem:** Stylometric signal 2 has insufficient data; metrics become unreliable.

**System behavior:** Stylometric signal may produce noisy scores. LLM signal may be more reliable.

**Outcome:** System will still produce a confidence score, but it should be interpreted cautiously.

**Mitigation:** Implement minimum text length check (e.g., 100 chars). Return error if text too short. Alternative: Log warning in audit trail that confidence is low due to text length.

---

### Edge Case 5: Code or Technical Documentation
**Scenario:** Submission is code snippet or technical documentation with specific structure (variable names, syntax, comments).

**Problem:** Code has very different statistical properties than prose. Stylometric signal will produce nonsensical results.

**System behavior:** Both signals will likely score unpredictably. System still produces a score, but it's not calibrated for code.

**Outcome:** Unreliable classification of code as AI or human.

**Mitigation:** Detect and reject code submissions (check for common programming keywords, syntax patterns). Or: Note in README that system is designed for prose, not code.

---

## 6. Architecture

### System Flow Diagram: Submission Path
```
┌─────────────┐
│ POST /submit│ (text, creator_id)
└──────┬──────┘
       │
       ▼
┌──────────────────────┐
│ Extract & Validate   │
│ - Check min length   │
│ - Check not empty    │
└──────┬───────────────┘
       │
       ▼
    ┌──────────────┐       ┌──────────────┐
    │   Signal 1   │       │   Signal 2   │
    │ LLM-based    │       │ Stylometric  │
    │ assessment   │       │ features     │
    │ (Groq API)   │       │ analysis     │
    └──────┬───────┘       └──────┬───────┘
           │                      │
           │ score: 0-1           │ score: 0-1
           │                      │
           └───────────┬──────────┘
                       │
                       ▼
            ┌─────────────────────┐
            │ Confidence Scoring   │
            │ Combine signals      │
            │ final_score = avg    │
            └────────┬────────────┘
                     │
                     ▼
            ┌─────────────────────┐
            │ Label Generation    │
            │ Map score to label  │
            └────────┬────────────┘
                     │
        ┌────────────┴─────────────┐
        │                          │
        ▼                          ▼
    ┌────────────┐         ┌──────────────┐
    │ Audit Log  │         │ Response     │
    │ - Write    │         │ content_id   │
    │   entry    │         │ attribution  │
    │            │         │ confidence   │
    └────────────┘         │ label        │
                           └──────────────┘
```

### System Flow Diagram: Appeal Path
```
┌──────────────┐
│ POST /appeal │ (content_id, reasoning)
└──────┬───────┘
       │
       ▼
┌──────────────────────┐
│ Lookup original      │
│ submission by ID     │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────────┐
│ Update content status    │
│ classified → under_review│
└──────┬───────────────────┘
       │
       ▼
┌────────────────────────────────┐
│ Audit Log - Write appeal entry │
│ - appeal_timestamp             │
│ - appeal_reasoning             │
│ - original_attribution         │
│ - original_confidence          │
│ - action: "appeal"             │
└──────┬─────────────────────────┘
       │
       ▼
┌──────────────────┐
│ Return response  │
│ status:          │
│ "appeal_received"│
└──────────────────┘
```

### Component Breakdown

**Submission Endpoint (`POST /submit`)**
- Accepts JSON with `text` and `creator_id`
- Validates input (non-empty, min length)
- Calls Signal 1 and Signal 2 (can run in parallel)
- Runs confidence scoring
- Generates transparency label
- Logs to audit trail
- Returns JSON response with `content_id`, `attribution`, `confidence`, `label`

**Signal 1 Function (LLM-based)**
- Input: text string
- Makes API call to Groq with structured prompt
- Parses response into score (0-1)
- Returns `{"score": float, "reasoning": string, "patterns": list}`

**Signal 2 Function (Stylometric)**
- Input: text string
- Computes 6 stylometric metrics
- Normalizes each to 0-1 scale
- Averages into single score
- Returns `{"score": float, "metrics": dict}`

**Confidence Scoring Logic**
- Input: signal_1_score, signal_2_score
- Output: confidence_score (0-1)
- Simple: `(s1 + s2) / 2`

**Label Generator**
- Input: confidence_score
- Output: label text (one of 3 variants)
- Logic: if score < 0.33: variant 1; if 0.33-0.67: variant 2; if > 0.67: variant 3

**Audit Log**
- Structured JSON entries
- Written to JSON file or SQLite database
- Includes all submission, signal, and appeal data
- `GET /log` endpoint returns recent entries

**Appeals Endpoint (`POST /appeal`)**
- Accepts JSON with `content_id` and `creator_reasoning`
- Looks up original submission
- Updates status to "under_review"
- Logs appeal entry
- Returns confirmation

---

## 7. Rate Limiting

### Chosen Limits
- **Per-minute limit:** 10 requests per minute per IP
- **Per-day limit:** 100 requests per day per IP

### Reasoning

**Use case:** A creator submitting their own work for checking + occasional rechecks
- 10 per minute: Allows submission, waiting for response, and 1-2 rechecks without hitting limit
- 100 per day: Allows ~7 submissions per hour, all day — sufficient for legitimate review workflow

**Abuse prevention:**
- 10/min prevents rapid-fire probing or automated attacks
- 100/day prevents weaponization (e.g., scanning thousands of texts)
- Targets are creators doing legitimate review, not attackers

**Real-world impact:**
- Legitimate users won't hit these limits in normal usage
- Users who hit limits are likely either: (a) scripting/automating, (b) confused about the service, or (c) actually abusing it
- If needed, rate limits can be relaxed for verified accounts (not implemented in MVP)

---

## 8. Audit Log Specification

### Log Entry Schema

Every log entry is a JSON object with the following fields:

**Submission Entry:**
```json
{
  "content_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-04-01T10:00:00.000Z",
  "creator_id": "user-123",
  "text_length": 245,
  "attribution": "likely_ai",
  "confidence": 0.78,
  "signal_1_name": "llm_assessment",
  "signal_1_score": 0.81,
  "signal_1_reasoning": "Text contains 5 clichéd transitions and formal register.",
  "signal_2_name": "stylometric",
  "signal_2_score": 0.75,
  "signal_2_metrics": {
    "sentence_length_variance": 0.35,
    "type_token_ratio": 0.68,
    "punctuation_entropy": 0.52,
    "passive_voice_ratio": 0.81,
    "avg_word_length": 0.59,
    "word_frequency_entropy": 0.71
  },
  "status": "classified",
  "action": "submit"
}
```

**Appeal Entry:**
```json
{
  "content_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-04-01T10:15:30.000Z",
  "creator_id": "user-123",
  "appeal_reasoning": "I wrote this myself. I'm an ESL speaker and I write formally.",
  "status": "under_review",
  "action": "appeal",
  "original_attribution": "likely_ai",
  "original_confidence": 0.78,
  "original_signal_1_score": 0.81,
  "original_signal_2_score": 0.75
}
```

### Log Storage
- Format: JSON (one entry per line, newline-delimited JSON or array of objects)
- File: `audit.log.json` or SQLite database `audit.db`
- Appended to in real-time (new submissions/appeals added immediately)
- `GET /log` endpoint returns most recent 50 entries

---

## 9. AI Tool Plan

### Milestone 3: Submission Endpoint + First Signal
**Prompt sections from planning.md:**
- Section 1 (Detection Signals): Full description of Signal 1 (LLM-based assessment)
- Section 6 (Architecture): Submission flow diagram

**Prompt request:**
"Given the signal description and architecture diagram, generate:
1. Flask app skeleton with `POST /submit` route that accepts `text` and `creator_id`
2. Function `assess_signal_1(text: str) -> dict` that calls Groq API with the structured prompt and returns `{score: float, reasoning: str}`
3. Validation logic to check text is non-empty and min 50 characters
4. Return structure for `/submit` with placeholder confidence and label (we'll fill these in M4)

The signal 1 function must call the Groq API with a prompt that asks to rate AI-generation likelihood on 0-100, then normalize to 0-1."

**Verification:**
- Signal 1 function takes a string and returns a dict with `score`, `reasoning`, `patterns`
- Flask route accepts POST with JSON body
- Route calls signal 1 and returns response with `content_id`, `attribution`, `confidence` (placeholder), `label` (placeholder)
- Test with: highly formal text, casual text, clearly AI-like text

---

### Milestone 4: Second Signal + Confidence Scoring
**Prompt sections from planning.md:**
- Section 1 (Detection Signals): Full description of Signal 2 (Stylometric)
- Section 2 (Confidence Scoring): Scoring logic and threshold mappings
- Section 6 (Architecture): Submission flow diagram

**Prompt request:**
"Given the signal description, threshold mappings, and architecture diagram, generate:
1. Function `assess_signal_2(text: str) -> dict` that computes 6 stylometric metrics and returns `{score: float, metrics: dict}`
2. Function `compute_confidence(signal_1_score: float, signal_2_score: float) -> float` that combines scores
3. Function `determine_attribution(confidence: float) -> str` that returns 'likely_human', 'uncertain', or 'likely_ai' based on thresholds

Metrics to compute:
- sentence_length_variance (0-1 normalized, 0=consistent, 1=varied)
- type_token_ratio (0-1, 0=high vocab diversity, 1=low)
- punctuation_entropy (0-1)
- passive_voice_ratio (0-1, 0=active, 1=passive)
- avg_word_length (0-1 normalized)
- word_frequency_entropy (0-1)

Confidence combining: average the two signal scores.

Thresholds (from planning.md Section 2):
- < 0.33: likely_human
- 0.33-0.67: uncertain
- > 0.67: likely_ai"

**Verification:**
- Signal 2 produces different scores for clearly AI vs. clearly human text
- Confidence score varies meaningfully (0.3 vs 0.7 vs 0.9 should look different)
- Thresholds match the specification exactly
- Test with the 4 provided test inputs and verify scores are reasonable

---

### Milestone 5: Production Layer
**Prompt sections from planning.md:**
- Section 3 (Transparency Label Design): All three label variants (word-for-word)
- Section 4 (Appeals Workflow): Appeal submission and system behavior
- Section 6 (Architecture): Both submission and appeal flow diagrams
- Section 8 (Audit Log): Log entry schema

**Prompt request:**
"Given the label specifications, appeals workflow, architecture diagrams, and audit log schema, generate:
1. Function `generate_label(confidence: float) -> str` that returns the exact label text from the three variants based on confidence thresholds
2. Endpoint `POST /appeal` that accepts `content_id` and `creator_reasoning`, looks up the original submission, updates status to 'under_review', logs the appeal, and returns confirmation
3. Function `log_entry(action: str, **kwargs) -> dict` that creates a structured audit log entry per the schema
4. Endpoint `GET /log` that returns the audit log as JSON

Label mappings:
- confidence < 0.33: Variant 1 (Likely Human-Written)
- 0.33 <= confidence < 0.67: Variant 2 (Cannot Determine Authorship)
- confidence >= 0.67: Variant 3 (Likely AI-Generated)

Appeal workflow:
- Lookup submission by content_id
- Update status from 'classified' to 'under_review'
- Create audit log entry with action='appeal'
- Return {status: 'appeal_received'}

Audit log entries must include both signal scores, confidence, and all other fields per the schema."

**Verification:**
- All 3 label variants are reachable and show different text
- Appeal endpoint updates status correctly
- Appeal and submission appear in audit log with correct fields
- `GET /log` returns valid JSON with at least 3 entries

---

## 10. Testing Strategy

### Unit Tests (per signal)
- Signal 1: Test with 2-3 known AI samples, 2-3 known human samples
- Signal 2: Test stylometric computation, verify metrics fall in 0-1 range

### Integration Tests (signal combination)
- Clearly AI text: both signals should score > 0.65, combined confidence > 0.67
- Clearly human text: both signals should score < 0.33, combined confidence < 0.33
- Borderline text: confidence should fall in 0.40-0.60 range

### Label Tests
- Submit text with confidence 0.2 → verify Variant 1 (Likely Human)
- Submit text with confidence 0.5 → verify Variant 2 (Uncertain)
- Submit text with confidence 0.8 → verify Variant 3 (Likely AI)

### Appeal Tests
- Submit content, then appeal with content_id → verify status changes to "under_review"
- Check audit log for both submission and appeal entries

### Rate Limiting Tests
- Send 12 requests in rapid succession → verify 10 return 200, next 2 return 429

---

## 11. API Reference (Summary)

### POST /submit
**Request:**
```json
{
  "text": "string, 50-5000 chars",
  "creator_id": "string, 1-100 chars"
}
```

**Response:**
```json
{
  "content_id": "uuid",
  "attribution": "likely_human|uncertain|likely_ai",
  "confidence": 0.0 to 1.0,
  "label": "string (one of 3 variants)"
}
```

### POST /appeal
**Request:**
```json
{
  "content_id": "uuid",
  "creator_reasoning": "string, 10-5000 chars"
}
```

**Response:**
```json
{
  "status": "appeal_received"
}
```

### GET /log
**Request:** None

**Response:**
```json
{
  "entries": [
    { "content_id": "...", "timestamp": "...", ...submission entry... },
    { "content_id": "...", "timestamp": "...", ...appeal entry... },
    ...
  ]
}
```

---

## Summary

This specification provides:
1. ✓ Two complementary detection signals with clear strengths/blind spots
2. ✓ Meaningful confidence scoring (0.6 ≠ 0.95)
3. ✓ Three distinct label variants that change with confidence
4. ✓ Appeals workflow with status tracking
5. ✓ Rate limiting with documented reasoning
6. ✓ Structured audit logging
7. ✓ Edge case analysis
8. ✓ Architecture diagrams for both submission and appeal flows
9. ✓ AI tool prompting strategy for each milestone

Ready for Milestone 3 implementation.
