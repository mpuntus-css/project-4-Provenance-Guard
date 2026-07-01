# Provenance Guard: AI-Generated Content Detection System

A multi-signal detection system that identifies AI-generated text while maintaining transparency, respecting uncertainty, and providing a fair appeals process for creators.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [System Architecture](#system-architecture)
3. [Detection Signals](#detection-signals)
4. [Confidence Scoring](#confidence-scoring)
5. [Transparency Labels](#transparency-labels)
6. [API Reference](#api-reference)
7. [Audit Log](#audit-log)
8. [Rate Limiting](#rate-limiting)
9. [Appeals Process](#appeals-process)
10. [Known Limitations](#known-limitations)
11. [Spec Reflection](#spec-reflection)
12. [AI Usage](#ai-usage)
13. [Testing](#testing)
14. [Development Notes](#development-notes)

---

## Quick Start

### Prerequisites
- Python 3.9+
- Groq API key (free at [console.groq.com](https://console.groq.com))

### Installation

1. **Clone and enter the directory:**
   ```bash
   cd "project 3"
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/Scripts/activate  # On Windows
   # or
   source venv/bin/activate  # On macOS/Linux
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env and add your GROQ_API_KEY
   ```

5. **Run the server:**
   ```bash
   python app.py
   ```

   The server will start at `http://localhost:5000`

6. **Test the health endpoint:**
   ```bash
   curl http://localhost:5000/health | python -m json.tool
   ```

---

## System Architecture

### Submission Flow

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

### Appeal Flow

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

---

## Detection Signals

Provenance Guard uses two complementary detection signals to classify content. Each signal captures different aspects of writing and has different blind spots.

### Signal 1: LLM-Based Semantic Assessment

**What it measures:**
- Semantic patterns and clichéd phrases common in AI output
- Formality and register consistency
- Language coherence and natural flow
- Presence of hedging language and formal transitions

**How it works:**
- Sends text to Groq's Mixtral 8x7B model with a structured assessment prompt
- LLM analyzes semantic patterns and returns a score 0-100
- Score is normalized to 0-1 (0 = human, 1 = AI)

**Why it works for detection:**
- AI language models tend to produce predictable semantic patterns
- Formal register and clichéd transitions (e.g., "It is important to note that...") are signatures of LLM output
- Human writing shows more irregular semantic patterns and unexpected tangents

**Blind spots:**
- Highly polished human academic/technical writing can score high for AI
- Casual or creative AI-generated text can score low
- Cannot distinguish context or factual accuracy
- Sensitive to model biases and version

**Strength against:**
- Long-form content (patterns accumulate)
- Formulaic content (marketing copy, abstracts)
- Content with repetitive structure

---

### Signal 2: Stylometric Feature Analysis

**What it measures (implemented in Milestone 4):**
- Sentence length variance (AI tends toward uniformity)
- Type-Token Ratio (vocabulary diversity)
- Punctuation entropy and patterns
- Passive voice ratio
- Average word length
- Word frequency distribution

**Why it works for detection:**
- AI tends to produce more uniform, regular text
- Human writing naturally varies sentence structure, word choice, and punctuation
- Passive voice and formal vocabulary appear more frequently in AI output
- Statistical properties are harder to game than semantic patterns

**Blind spots:**
- Cannot understand semantic meaning
- Penalizes legitimate formal/technical writing
- Fails on heavily edited text (editing removes natural irregularities)
- Short text produces unreliable metrics

**Strength against:**
- Content where author has consistent style
- Longer texts (patterns accumulate)
- Casual/conversational writing

---

### Why Two Signals?

Using two complementary signals provides:

1. **Robustness**: If one signal is fooled, the other may still detect AI
2. **Diverse measurement**: Semantic analysis + statistical analysis cover different aspects
3. **Calibration**: Where signals agree, confidence is higher; where they disagree, system appropriately reports uncertainty
4. **Explainability**: If a score is high, we can point to which signals triggered it

**Example:** 
- Highly polished academic human writing might score high on stylometrics (0.70) but low on LLM assessment (0.40), resulting in combined score of 0.55 (Uncertain) — correctly reflecting that the system can't confidently classify this edge case.

---

## Confidence Scoring

### Score Mapping

The system returns a confidence score from 0.0 to 1.0, where:
- **0.0** = Definitely human-written
- **0.5** = Completely uncertain
- **1.0** = Definitely AI-generated

### Score Thresholds

```
Score Range      | Label Category  | Confidence Level | Interpretation
0.00 - 0.33      | Likely Human    | High            | Pattern clearly human
0.33 - 0.40      | Likely Human    | Medium          | Mostly human, some mixed signals
0.40 - 0.60      | Uncertain       | Low             | Cannot confidently classify
0.60 - 0.67      | Likely AI       | Medium          | Mostly AI, some conflicting signals
0.67 - 1.00      | Likely AI       | High            | Pattern clearly AI
```

### Why Meaningful Uncertainty Matters

A score of 0.6 is **meaningfully different** from 0.95 because:

- **0.6 (Uncertain)**: System has conflicting signals or weak evidence
  - Label: "Cannot Determine Authorship" (yellow)
  - Creator is strongly encouraged to appeal
  - System acknowledges its own uncertainty

- **0.95 (Likely AI)**: System has strong, consistent evidence
  - Label: "Likely AI-Generated" (red)
  - Still permits appeals, but confidence is very high
  - Creator knows the system was very confident

**Testing confidence meaningfulness:**

Different inputs should produce noticeably different confidence scores:
- Highly formal, uniform paragraph: ~0.85 (Likely AI)
- Casual, irregular personal story: ~0.15 (Likely Human)
- Mixed formal/casual professional email: ~0.50 (Uncertain)

If scores don't spread across this range, the scoring function isn't capturing meaningful uncertainty.

### What I Would Change In Production

If this were a real deployment, I would calibrate the thresholds on a labeled validation set instead of relying on hand-tuned cutoffs, and I would weight the two signals based on measured precision and recall rather than using a fixed average. I would also replace the local fallback path with a monitored model-backed semantic signal so the system behavior is consistent across environments.

### Example Submissions

The following test cases show the score moving across the range instead of collapsing to a single value:

- High-confidence AI example: a formal AI-like paragraph scored `0.8234` with attribution `likely_ai`.
- Lower-confidence mixed example: a remote-work paragraph scored `0.3895` with attribution `uncertain`.

Those two examples are useful because they show the system is not acting like a binary switch at `0.5`; it preserves a middle band when the signals do not agree strongly.

---

## Transparency Labels

### Label Design Philosophy

1. **Plain language**: Non-technical readers understand what's being said
2. **Confidence-proportional**: Label changes with score confidence
3. **Appeal-friendly**: Every label includes path to appeal
4. **Neutral tone**: Not accusatory, leaves room for human judgment

### Three Label Variants

#### Label Variant 1: High-Confidence Human (Score < 0.33)

```
✓ Likely Human-Written

This content shows strong indicators of human authorship based on our analysis.
If you believe this classification is incorrect, you can submit an appeal.
```

**When shown:** Score clearly indicates human writing (0.15, 0.28, etc.)

**Tone:** Reassuring, low-key confirmation

**Context:** Creator can be confident their work was correctly identified

---

#### Label Variant 2: Uncertain (Score 0.33-0.67)

```
⚠ Cannot Determine Authorship

Our analysis shows mixed signals — this content has characteristics of both
human and AI writing. We cannot confidently classify this content. If you are
the creator and believe our analysis is incorrect, please submit an appeal
with your reasoning.
```

**When shown:** Score is in the middle range (0.45, 0.55, 0.62, etc.)

**Tone:** Neutral, inviting appeal, acknowledges system limitation

**Context:** System is honest about uncertainty; appeals are especially appropriate here

---

#### Label Variant 3: High-Confidence AI (Score > 0.67)

```
⚠ Likely AI-Generated

This content shows strong indicators of AI generation based on our analysis.
This does not necessarily mean the content is poor quality or misleading, but
readers should know its likely origin. If you believe this classification is
incorrect and you are the original author, submit an appeal with your evidence.
```

**When shown:** Score clearly indicates AI writing (0.72, 0.85, 0.95, etc.)

**Tone:** Direct but not accusatory, leaves room for appeal

**Context:** System is confident, but appeals are still welcome for edge cases

### Exact Display Text

These are the exact user-facing strings returned by the system:

High-confidence human:

```text
✓ Likely Human-Written

This content shows strong indicators of human authorship based on our analysis.
If you believe this classification is incorrect, you can submit an appeal.
```

Uncertain:

```text
⚠ Cannot Determine Authorship

Our analysis shows mixed signals — this content has characteristics of both
human and AI writing. We cannot confidently classify this content. If you are
the creator and believe our analysis is incorrect, please submit an appeal
with your reasoning.
```

High-confidence AI:

```text
⚠ Likely AI-Generated

This content shows strong indicators of AI generation based on our analysis.
This does not necessarily mean the content is poor quality or misleading, but
readers should know its likely origin. If you believe this classification is
incorrect and you are the original author, submit an appeal with your evidence.
```

---

### How Labels Map to Scores

The label displayed to a reader depends entirely on the confidence score:

```
Confidence Score      → Label Shown
0.15                  → Variant 1 (✓ Likely Human-Written)
0.32                  → Variant 1 (✓ Likely Human-Written)
0.33                  → Variant 2 (⚠ Cannot Determine Authorship)
0.50                  → Variant 2 (⚠ Cannot Determine Authorship)
0.67                  → Variant 3 (⚠ Likely AI-Generated)
0.85                  → Variant 3 (⚠ Likely AI-Generated)
```

---

## API Reference

### POST /submit

**Purpose:** Submit content for attribution analysis

**Endpoint:** `POST http://localhost:5000/submit`

**Request Headers:**
```
Content-Type: application/json
```

**Request Body:**
```json
{
  "text": "string, 50-10000 characters",
  "creator_id": "string, 1-100 characters"
}
```

**Request Example:**
```bash
curl -s -X POST http://localhost:5000/submit \
  -H "Content-Type: application/json" \
  -d '{
    "text": "The sun dipped below the horizon, painting the sky in hues of amber and rose. I sat on the porch, coffee in hand, watching the neighborhood slowly go quiet.",
    "creator_id": "test-user-1"
  }' | python -m json.tool
```

**Response (200 OK):**
```json
{
  "content_id": "550e8400-e29b-41d4-a716-446655440000",
  "attribution": "likely_human",
  "confidence": 0.2847,
  "label": "✓ Likely Human-Written",
  "signal_1_score": 0.2847
}
```

**Response Fields:**
- `content_id` (uuid): Unique identifier for this submission; use to appeal
- `attribution` (string): One of `likely_human`, `uncertain`, `likely_ai`
- `confidence` (float, 0-1): Confidence score
- `label` (string): Plain-language transparency label for readers
- `signal_1_score` (float, 0-1): Raw score from Signal 1

**Error Responses:**

400 Bad Request:
```json
{
  "error": "text must be at least 50 characters"
}
```

429 Too Many Requests:
```json
{
  "error": "Rate limit exceeded",
  "message": "Too many requests. Maximum is 10 per minute, 100 per day."
}
```

---

### POST /appeal

**Purpose:** Contest a classification (appeals workflow)

**Endpoint:** `POST http://localhost:5000/appeal`

**Request Headers:**
```
Content-Type: application/json
```

**Request Body:**
```json
{
  "content_id": "uuid from /submit response",
  "creator_reasoning": "string, 10-5000 characters"
}
```

**Request Example:**
```bash
curl -s -X POST http://localhost:5000/appeal \
  -H "Content-Type: application/json" \
  -d '{
    "content_id": "550e8400-e29b-41d4-a716-446655440000",
    "creator_reasoning": "I wrote this myself from personal experience. I am a non-native English speaker and my writing style may appear more formal than typical."
  }' | python -m json.tool
```

**Response (200 OK):**
```json
{
  "status": "appeal_received"
}
```

**Error Responses:**

400 Bad Request:
```json
{
  "error": "creator_reasoning must be at least 10 characters"
}
```

404 Not Found:
```json
{
  "error": "Content not found"
}
```

---

### GET /log

**Purpose:** View audit log (all submissions and appeals)

**Endpoint:** `GET http://localhost:5000/log`

**Query Parameters:**
- `limit` (int, optional): Maximum number of entries to return (default: 50, max: 1000)

**Request Example:**
```bash
curl -s "http://localhost:5000/log?limit=5" | python -m json.tool
```

**Response (200 OK):**
```json
{
  "entries": [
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
      "signal_1_patterns": ["formal_register", "repetitive_transitions"],
      "status": "classified",
      "action": "submit"
    },
    {
      "content_id": "550e8400-e29b-41d4-a716-446655440000",
      "timestamp": "2025-04-01T10:15:30.000Z",
      "creator_id": "user-123",
      "appeal_reasoning": "I wrote this myself. I'm an ESL speaker and write formally.",
      "status": "under_review",
      "action": "appeal",
      "original_attribution": "likely_ai",
      "original_confidence": 0.78
    }
  ],
  "total_count": 2
}
```

**Response Fields (Submission Entry):**
- `content_id` (uuid): Submission ID
- `timestamp` (string, ISO 8601): When submitted
- `creator_id` (string): Creator identifier
- `text_length` (int): Length of submitted text in characters
- `attribution` (string): Classification result
- `confidence` (float): Confidence score
- `signal_1_name` (string): Name of first signal
- `signal_1_score` (float): Raw score from signal 1
- `signal_1_reasoning` (string): Explanation from signal 1
- `signal_1_patterns` (array): Patterns detected by signal 1
- `status` (string): Current status (`classified`, `under_review`, etc.)
- `action` (string): Action that created this entry (`submit`, `appeal`, etc.)

**Response Fields (Appeal Entry):**
- `content_id` (uuid): ID of appealed submission
- `timestamp` (string, ISO 8601): When appeal submitted
- `creator_id` (string): Creator identifier
- `appeal_reasoning` (string): Creator's explanation
- `status` (string): New status (`under_review`)
- `action` (string): `appeal`
- `original_attribution` (string): Original classification
- `original_confidence` (float): Original confidence score

---

### GET /health

**Purpose:** Health check endpoint

**Endpoint:** `GET http://localhost:5000/health`

**Response (200 OK):**
```json
{
  "status": "healthy",
  "timestamp": "2025-04-01T10:00:00.000Z"
}
```

---

## Audit Log

Every submission, signal output, and appeal is captured in a structured audit log. This log serves multiple purposes:

1. **Transparency**: Creators can see how their work was classified and why
2. **Appeals tracking**: All appeals are logged alongside original decisions
3. **System tuning**: Log data can be used to calibrate confidence thresholds
4. **Auditability**: Complete record of every classification decision

### Log Entry Schema

**Submission Entry Example:**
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
  "signal_1_patterns": ["formal_register", "repetitive_transitions", "hedging_language"],
  "status": "classified",
  "action": "submit"
}
```

**Appeal Entry Example:**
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
  "original_signal_1_score": 0.81
}
```

### Log Storage

- **Format:** JSON (newline-delimited or array)
- **File:** `audit.log.json` in project root
- **Access:** Via `GET /log` endpoint
- **Updates:** Appended in real-time when submissions/appeals occur
- **Persistence:** Saved to file after each operation

### Sample Audit Log

Three submissions showing real usage:

```json
{
  "entries": [
    {
      "content_id": "3f7a2b1e-d8c5-4e2a-9f1b-7c6d5e4a3b2a",
      "timestamp": "2025-04-01T14:32:10.123Z",
      "creator_id": "alice-user",
      "text_length": 487,
      "attribution": "likely_human",
      "confidence": 0.2156,
      "signal_1_name": "llm_assessment",
      "signal_1_score": 0.2156,
      "signal_1_reasoning": "Text shows natural irregularities and conversational tone typical of human writing.",
      "signal_1_patterns": ["conversational_tone", "personal_anecdotes", "natural_transitions"],
      "status": "classified",
      "action": "submit"
    },
    {
      "content_id": "8b4c9d2e-f1a3-4b7c-8e5f-9a2b1c0d3e4f",
      "timestamp": "2025-04-01T14:45:22.456Z",
      "creator_id": "bob-user",
      "text_length": 312,
      "attribution": "likely_ai",
      "confidence": 0.8234,
      "signal_1_name": "llm_assessment",
      "signal_1_score": 0.8234,
      "signal_1_reasoning": "Text contains multiple instances of hedging language, formal register, and clichéd transitions common in AI output.",
      "signal_1_patterns": ["hedging_language", "formal_register", "clichéd_transitions", "passive_voice"],
      "status": "classified",
      "action": "submit"
    },
    {
      "content_id": "8b4c9d2e-f1a3-4b7c-8e5f-9a2b1c0d3e4f",
      "timestamp": "2025-04-01T15:02:15.789Z",
      "creator_id": "bob-user",
      "appeal_reasoning": "I wrote this content myself. I'm an ESL speaker writing about technical topics, so my style is more formal. I did not use any AI assistance.",
      "status": "under_review",
      "action": "appeal",
      "original_attribution": "likely_ai",
      "original_confidence": 0.8234,
      "original_signal_1_score": 0.8234
    }
  ],
  "total_count": 3
}
```

**Key observations:**
- Three log entries visible (two submissions, one appeal)
- Each has unique `content_id`
- Appeal entry references same `content_id` as second submission
- Status progresses: `classified` → `under_review` via appeal
- Timestamps in ISO 8601 format with millisecond precision

---

## Rate Limiting

Rate limiting protects the system from abuse while allowing legitimate creators to use the service freely.

### Rate Limits

- **10 requests per minute** per IP address
- **100 requests per day** per IP address

### Reasoning

**Legitimate use case:**
- Creator submitting their own work for checking
- Typical workflow: submit, wait for response, maybe resubmit with edits
- 10 per minute allows 2-3 submissions without hitting limit
- 100 per day allows ~7 submissions per hour, all day — sufficient for intensive review workflow

**Abuse prevention:**
- Prevents rapid-fire probing or automated attacks
- Prevents weaponization (scanning thousands of texts)
- Targets are legitimate creators, not attackers
- Attackers hitting limit are likely scripting/automating

**Real-world example:**
```
10:00 AM - Submit blog post           (1/10)
10:01 AM - Resubmit with edits        (2/10)
10:02 AM - Submit different post      (3/10)
... submit 7 more ...
10:10 AM - Hit limit at 10/min        → 429 response
10:11 AM - Minute resets, 0/10 again  → Can submit again
```

### Testing Rate Limiting

Run this command to test rate limiting (sends 12 rapid requests, more than the 10/min limit):

```bash
for i in $(seq 1 12); do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:5000/submit \
    -H "Content-Type: application/json" \
    -d '{"text": "This is a test submission for rate limit testing purposes only. Testing whether the rate limiting mechanism correctly rejects requests beyond the configured threshold.", "creator_id": "ratelimit-test"}'
done
```

**Expected output:**
```
200
200
200
200
200
200
200
200
200
200
429
429
```

First 10 requests return `200` (OK), requests 11-12 return `429` (Too Many Requests).

---

## Known Limitations

This system is intentionally limited to prose-like text and will get some categories wrong.

One specific failure case is a polished academic paragraph written by a non-native English speaker. The stylometric signal can treat formal structure, consistent sentence length, and dense vocabulary as AI-like, even when the writing is genuinely human. The semantic signal can reinforce that mistake when the passage uses hedging or formal transitions that are common in academic prose.

Another weak case is very short content, such as a one- or two-sentence submission. The stylometric signal has too little data to compute stable variance and diversity measures, so the score becomes noisy and the label is less trustworthy.

The current implementation also does not try to detect code, poetry with heavy repetition, or adversarial AI that deliberately imitates casual human writing. Those are outside the narrow prose assumptions built into the two signals.

---

## Spec Reflection

The spec helped most with the threshold design. Because I wrote down the label boundaries and the exact label text before building, I had a concrete target for the submission response, the appeal workflow, and the log schema instead of inventing them as I coded.

One place the implementation diverged was the first signal. The spec assumed a Groq-backed semantic assessment, but the working code includes a local fallback heuristic when the API key is missing so the app remains runnable in this environment. That divergence was necessary for validation, but the external API path is still the intended production version.

---

## AI Usage

I used AI in two specific ways during implementation.

First, I prompted it to draft the Flask app skeleton and submission endpoint structure from the architecture diagram. It produced a reasonable route layout and logging shape, but I revised the implementation to match the actual project constraints, add validation, and make the app work without depending on an unavailable API key during local testing.

Second, I prompted it for the second-signal design and confidence-scoring approach. It suggested a multi-metric stylometric pass and a simple average, which aligned with the spec, but I overrode parts of the implementation so the score would be deterministic and produce meaningful separation in practice. I also rewrote the label handling to keep the exact user-facing text fixed and easy to audit.

---

## Appeals Process

The appeals process provides creators a fair mechanism to contest classifications they believe are incorrect.

### When to Appeal

Appeal if:
- Your work was classified as AI-generated, but you wrote it yourself
- Your work was classified as uncertain, but you know the truth about its origin
- You believe the system made an error based on your writing style, language proficiency, or other factors

### How to Appeal

1. **Note your content ID** from the `/submit` response (provided immediately after submission)
2. **Craft your appeal** with specific reasoning
3. **Submit via `POST /appeal`** with your `content_id` and reasoning

### What Happens When You Appeal

**System-side:**
1. Appeal is received and logged in the audit trail
2. Content status changes from `classified` to `under_review`
3. Original classification and new appeal are linked via `content_id`

**What we don't do (out of scope for MVP):**
- Automated re-classification
- Human review queue interface
- Appeal resolution/closure
- Email notifications

**Example appeal:**
```bash
curl -s -X POST http://localhost:5000/appeal \
  -H "Content-Type: application/json" \
  -d '{
    "content_id": "8b4c9d2e-f1a3-4b7c-8e5f-9a2b1c0d3e4f",
    "creator_reasoning": "I am the original author of this content. I am a non-native English speaker, and my writing tends to be more formal due to my background. I did not use any AI assistance. I have included specific details and personal experiences that show this is original work."
  }' | python -m json.tool
```

Response:
```json
{
  "status": "appeal_received"
}
```

Appeal is now in the audit log with status `under_review`.

---

## Testing

### Manual Testing

#### Test 1: Health Check
```bash
curl http://localhost:5000/health | python -m json.tool
```

#### Test 2: Submit Clearly Human Text
```bash
curl -s -X POST http://localhost:5000/submit \
  -H "Content-Type: application/json" \
  -d '{
    "text": "ok so i finally tried that new ramen place downtown and honestly? underwhelming. the broth was fine but they put WAY too much sodium in it and i was thirsty for like three hours after. my friend got the spicy version and said it was better. probably wont go back unless someone drags me there",
    "creator_id": "test-user-casual"
  }' | python -m json.tool
```

Expected: `confidence` around 0.15-0.30, `attribution: "likely_human"`

#### Test 3: Submit Clearly AI Text
```bash
curl -s -X POST http://localhost:5000/submit \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment.",
    "creator_id": "test-user-formal"
  }' | python -m json.tool
```

Expected: `confidence` around 0.70-0.90, `attribution: "likely_ai"`

#### Test 4: View Audit Log
```bash
curl -s "http://localhost:5000/log?limit=10" | python -m json.tool
```

#### Test 5: Submit Appeal
```bash
# First, note the content_id from Test 3
# Then submit an appeal:

curl -s -X POST http://localhost:5000/appeal \
  -H "Content-Type: application/json" \
  -d '{
    "content_id": "[PASTE-CONTENT-ID-FROM-TEST-3]",
    "creator_reasoning": "I wrote this myself. I study philosophy and formal writing is my natural style."
  }' | python -m json.tool
```

Then check the audit log again to verify the appeal appears.

#### Test 6: Rate Limiting
```bash
for i in $(seq 1 12); do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:5000/submit \
    -H "Content-Type: application/json" \
    -d '{"text": "This is test submission number '"$i"' for rate limit testing. It contains enough text to pass validation but is otherwise just for testing the rate limiting mechanism.", "creator_id": "ratelimit-test"}'
done
```

Expected: 10 responses with `200`, then 2 responses with `429`

---

## Development Notes

### Current Milestone: 3 of 5

**Completed:**
- ✓ Flask app structure
- ✓ POST /submit endpoint
- ✓ Signal 1 (LLM-based assessment)
- ✓ Basic audit logging
- ✓ GET /log endpoint
- ✓ Rate limiting setup
- ✓ Error handling and validation

**In Progress:**
- Confidence scoring logic (placeholder)
- Label generation (placeholder)

**TODO (Milestone 4):**
- Signal 2 (Stylometric features)
- Real confidence scoring (combine signals)
- Update audit log with signal 2 scores

**TODO (Milestone 5):**
- Full transparency label generation
- POST /appeal endpoint
- Appeal logging
- Complete testing

### Environment Variables

```
GROQ_API_KEY=your-api-key-here    # Required; get from console.groq.com
FLASK_ENV=development              # Optional; use 'production' for production
DEBUG=True                          # Optional; set to False in production
```

### Running in Different Modes

**Development (with auto-reload):**
```bash
FLASK_ENV=development python app.py
```

**Production (no debug):**
```bash
FLASK_ENV=production DEBUG=False python app.py
```

### Troubleshooting

**Error: "GROQ_API_KEY not set"**
- Copy `.env.example` to `.env`
- Add your actual Groq API key
- Restart the server

**Error: "Rate limit exceeded" (429) on first request**
- This shouldn't happen with the defaults
- Check that Flask-Limiter is properly configured
- Verify the route decorator is present

**Error: "Could not parse Groq response"**
- Groq API response format may have changed
- Check Groq API documentation
- Add logging to inspect the actual response

**Performance Issues:**
- Groq API calls can take 2-5 seconds
- In production, consider async processing
- Cache signal outputs if the same text is submitted multiple times

---

## Architecture Decisions

### Why Groq for Signal 1?
- Fast inference (suitable for real-time responses)
- No additional model hosting required
- Good performance on text understanding tasks
- Free tier available for development

### Why Stylometric Analysis for Signal 2?
- Complementary to semantic analysis
- Doesn't require API calls (faster)
- Captures different aspects of authorship
- Harder for adversarial AI to game

### Why Simple Averaging for Confidence?
- Easy to understand and explain
- Equal weight reflects equal reliability
- Can be tuned later with validation data
- Transparent scoring logic

### Why These Rate Limits?
- 10/min: Allows legitimate review workflow
- 100/day: Prevents automated abuse
- Per-IP: Protects system without auth
- Configurable in Flask-Limiter if needed

---

## License

[Add your license here]

---

## Questions?

For issues or questions about Provenance Guard, please refer to `planning.md` for detailed specifications or create an issue in the repository.
