"""
Provenance Guard: AI Detection System
Main Flask application with multi-signal detection pipeline.
"""

import json
import uuid
import os
import re
import math
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import logging

from flask import Flask, request, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from groq import Groq
import nltk
from nltk.tokenize import sent_tokenize, word_tokenize

# Download required NLTK data
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt', quiet=True)

# Initialize Flask app
app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Initialize rate limiter
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)

# Initialize Groq client (will be lazily initialized if key not provided)
groq_client = None

def get_groq_client():
    """Get or initialize Groq client."""
    global groq_client
    if groq_client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY environment variable not set")
        groq_client = Groq(api_key=api_key)
    return groq_client

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Audit log storage (in-memory for MVP, persisted to JSON file)
audit_log: List[Dict[str, Any]] = []
AUDIT_LOG_FILE = "audit.log.json"


def load_audit_log():
    """Load audit log from file if it exists."""
    global audit_log
    if os.path.exists(AUDIT_LOG_FILE):
        try:
            with open(AUDIT_LOG_FILE, 'r') as f:
                audit_log = json.load(f)
            logger.info(f"Loaded {len(audit_log)} audit log entries")
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Could not load audit log: {e}")
            audit_log = []


def save_audit_log():
    """Save audit log to file."""
    try:
        with open(AUDIT_LOG_FILE, 'w') as f:
            json.dump(audit_log, f, indent=2)
    except IOError as e:
        logger.error(f"Could not save audit log: {e}")


def add_audit_entry(entry: Dict[str, Any]):
    """Add an entry to the audit log."""
    audit_log.append(entry)
    save_audit_log()


def create_content_id() -> str:
    """Generate a unique content ID."""
    return str(uuid.uuid4())


def get_current_timestamp() -> str:
    """Get current timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


# ============================================================================
# SIGNAL 1: LLM-Based Semantic Assessment
# ============================================================================

def _semantic_fallback_score(text: str) -> Dict[str, Any]:
    """Fallback semantic heuristic when the Groq API is unavailable."""
    lowered = text.lower()
    patterns = []
    score = 0.25

    hedges = ["it is important to note", "it is worth noting", "furthermore", "moreover", "in conclusion", "thus", "therefore"]
    formalities = ["stakeholders", "significant", "multifaceted", "implications", "deployment", "paradigm", "comprehensive"]
    casual_markers = ["ok so", "honestly", "kinda", "lol", "uh", "you know", "i guess"]

    hedge_hits = sum(1 for phrase in hedges if phrase in lowered)
    formal_hits = sum(1 for phrase in formalities if phrase in lowered)
    casual_hits = sum(1 for phrase in casual_markers if phrase in lowered)

    if hedge_hits:
        patterns.append("hedging_language")
        score += min(0.35, hedge_hits * 0.08)
    if formal_hits:
        patterns.append("formal_register")
        score += min(0.25, formal_hits * 0.05)
    if casual_hits:
        patterns.append("casual_register")
        score -= min(0.2, casual_hits * 0.05)

    repeated_phrases = len(re.findall(r"\b(\w{4,})\b(?:.*\b\1\b){2,}", lowered))
    if repeated_phrases:
        patterns.append("repetitive_structure")
        score += 0.15

    sentence_count = max(1, len(re.findall(r"[.!?]+", text)) + 1)
    avg_sentence_len = len(text.split()) / sentence_count
    if avg_sentence_len > 22:
        patterns.append("long_uniform_sentences")
        score += 0.1
    elif avg_sentence_len < 12:
        patterns.append("short_casual_sentences")
        score -= 0.1

    score = max(0.0, min(1.0, score))
    if score > 0.67:
        reasoning = "Text shows strong formal and repetitive patterns typical of AI-generated writing."
    elif score < 0.33:
        reasoning = "Text shows casual, irregular patterns more typical of human writing."
    else:
        reasoning = "Text shows mixed semantic signals, so confidence remains moderate."

    return {
        "score": score,
        "reasoning": reasoning,
        "patterns": patterns,
    }

def assess_signal_1(text: str) -> Dict[str, Any]:
    """
    Signal 1: LLM-based semantic assessment using Groq API.
    
    Analyzes semantic patterns, formality, clichéd phrases, and language
    coherence to assess likelihood of AI authorship.
    
    Args:
        text: The content to analyze
        
    Returns:
        Dict with:
        - score: float between 0-1 (0=human, 1=AI)
        - reasoning: str explanation of the assessment
        - patterns: list of patterns found
    """
    
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return _semantic_fallback_score(text)

    prompt = """Analyze the following text for indicators of AI generation. 
Rate the likelihood that this text was generated by an AI on a scale of 0-100, 
where 0 means definitely human-written and 100 means definitely AI-generated.

Consider these factors:
- Semantic patterns and clichés (e.g., "It is important to note that...")
- Language coherence and natural flow
- Formality and register consistency
- Presence of hedging language ("it could be argued", "it is worth noting")
- Vocabulary diversity and naturalness
- Presence of contradictions or inconsistencies
- Paragraph structure and transitions

TEXT:
{text}

Respond ONLY with a JSON object (no other text) in this exact format:
{{
    "ai_likelihood_score": <number 0-100>,
    "reasoning": "<brief explanation of key indicators>",
    "patterns": ["pattern1", "pattern2", ...]
}}"""

    try:
        client = get_groq_client()
        message = client.messages.create(
            model="mixtral-8x7b-32768",
            max_tokens=500,
            messages=[
                {"role": "user", "content": prompt.format(text=text[:2000])}
            ]
        )
        
        response_text = message.content[0].text.strip()
        result = json.loads(response_text)
        
        # Normalize score from 0-100 to 0-1
        score = result.get("ai_likelihood_score", 50) / 100.0
        reasoning = result.get("reasoning", "Unable to determine")
        patterns = result.get("patterns", [])
        
        return {
            "score": min(1.0, max(0.0, score)),
            "reasoning": reasoning,
            "patterns": patterns
        }
        
    except json.JSONDecodeError as e:
        logger.error(f"Could not parse Groq response: {e}")
        return _semantic_fallback_score(text)
    except Exception as e:
        logger.error(f"Error calling Groq API: {e}")
        return _semantic_fallback_score(text)


# ============================================================================
# SIGNAL 2: Stylometric Features Analysis
# ============================================================================

def assess_signal_2(text: str) -> Dict[str, Any]:
    """
    Signal 2: Stylometric features analysis.
    
    Analyzes statistical properties of text including sentence length variance,
    vocabulary diversity, punctuation patterns, and syntactic features.
    
    Args:
        text: The content to analyze
        
    Returns:
        Dict with:
        - score: float between 0-1 (0=human, 1=AI)
        - metrics: dict of individual metrics
    """
    
    try:
        text_clean = text.strip()
        if not text_clean or len(text_clean) < 20:
            return {"score": 0.5, "metrics": {}}

        sentences = [s.strip() for s in re.split(r"[.!?]+", text_clean) if s.strip()]
        words = re.findall(r"[A-Za-z']+", text_clean.lower())

        if not words:
            return {"score": 0.5, "metrics": {}}

        if len(sentences) < 2:
            sentences = [text_clean]

        sentence_lengths = [len(re.findall(r"[A-Za-z']+", sent.lower())) for sent in sentences]
        avg_sentence_len = sum(sentence_lengths) / len(sentence_lengths)
        variance = sum((length - avg_sentence_len) ** 2 for length in sentence_lengths) / len(sentence_lengths)
        std_dev = variance ** 0.5

        # AI tends to produce more uniform sentence lengths.
        sentence_length_ai = max(0.0, min(1.0, 1.0 - (std_dev / 8.0)))

        unique_words = len(set(words))
        total_words = len(words)
        type_token_ratio = unique_words / max(1, total_words)
        # Lower diversity implies more machine-like repetition.
        type_token_ai = max(0.0, min(1.0, 1.0 - type_token_ratio))

        punctuation_chars = re.findall(r"[.,;:!?\-—–()\[\]{}\"']", text_clean)
        if punctuation_chars:
            punct_counts = {}
            for punct in punctuation_chars:
                punct_counts[punct] = punct_counts.get(punct, 0) + 1
            total_punct = len(punctuation_chars)
            punct_entropy = -sum(
                (count / total_punct) * math.log2(count / total_punct + 1e-10)
                for count in punct_counts.values()
            )
            punctuation_ai = max(0.0, min(1.0, 1.0 - (punct_entropy / 3.0)))
        else:
            punct_entropy = 0.0
            punctuation_ai = 0.5

        passive_patterns = [
            r"\bwas\s+\w+ed\b",
            r"\bbeing\s+\w+ed\b",
            r"\bhave\s+been\b",
            r"\bhas\s+been\b",
            r"\bwere\s+\w+ed\b",
        ]
        passive_count = sum(len(re.findall(pattern, text_clean, re.IGNORECASE)) for pattern in passive_patterns)
        passive_ratio = passive_count / max(1, len(sentences))
        passive_ai = max(0.0, min(1.0, passive_ratio * 2.5))

        alpha_words = [word for word in words if word.isalpha()]
        avg_word_len = sum(len(word) for word in alpha_words) / max(1, len(alpha_words))
        word_length_ai = max(0.0, min(1.0, (avg_word_len - 4.0) / 4.0))

        significant_words = [word for word in alpha_words if len(word) > 2]
        if significant_words:
            freq = {}
            for word in significant_words:
                freq[word] = freq.get(word, 0) + 1
            total_significant = sum(freq.values())
            word_entropy = -sum(
                (count / total_significant) * math.log2(count / total_significant + 1e-10)
                for count in freq.values()
            )
            word_freq_ai = max(0.0, min(1.0, 1.0 - (word_entropy / 6.0)))
        else:
            word_entropy = 0.0
            word_freq_ai = 0.5

        score = (
            sentence_length_ai * 0.22 +
            type_token_ai * 0.22 +
            punctuation_ai * 0.12 +
            passive_ai * 0.18 +
            word_length_ai * 0.12 +
            word_freq_ai * 0.14
        )

        if len(text_clean) < 120:
            score = max(0.0, score - 0.08)

        metrics = {
            "sentence_length_variance": round(std_dev, 4),
            "type_token_ratio": round(type_token_ratio, 4),
            "punctuation_entropy": round(punct_entropy, 4),
            "passive_voice_ratio": round(passive_ratio, 4),
            "avg_word_length": round(avg_word_len, 4),
            "word_frequency_entropy": round(word_entropy, 4),
        }

        return {
            "score": max(0.0, min(1.0, score)),
            "metrics": metrics,
        }

    except Exception as e:
        logger.error(f"Error in signal 2 analysis: {e}")
        return {"score": 0.5, "metrics": {}}


# ============================================================================
# CONFIDENCE SCORING
# ============================================================================

def compute_confidence(signal_1_score: float, signal_2_score: float) -> tuple:
    """
    Compute combined confidence score from two signals.
    
    Args:
        signal_1_score: LLM assessment score (0-1)
        signal_2_score: Stylometric analysis score (0-1)
        
    Returns:
        Tuple of (confidence_score, attribution)
    """
    
    # Simple average of both signals (equal weight)
    confidence = (signal_1_score + signal_2_score) / 2.0
    
    # Map to attribution based on thresholds
    if confidence < 0.33:
        attribution = "likely_human"
    elif confidence < 0.67:
        attribution = "uncertain"
    else:
        attribution = "likely_ai"
    
    return confidence, attribution


def generate_label(confidence: float, attribution: str) -> str:
    """
    Generate transparency label based on confidence score.
    
    Args:
        confidence: Score 0-1
        attribution: 'likely_human', 'uncertain', or 'likely_ai'
        
    Returns:
        Label text to display to user
    """
    
    if attribution == "likely_human":
        return "✓ Likely Human-Written\n\nThis content shows strong indicators of human authorship based on our analysis. If you believe this classification is incorrect, you can submit an appeal."
    elif attribution == "uncertain":
        return "⚠ Cannot Determine Authorship\n\nOur analysis shows mixed signals — this content has characteristics of both human and AI writing. We cannot confidently classify this content. If you are the creator and believe our analysis is incorrect, please submit an appeal with your reasoning."
    else:  # likely_ai
        return "⚠ Likely AI-Generated\n\nThis content shows strong indicators of AI generation based on our analysis. This does not necessarily mean the content is poor quality or misleading, but readers should know its likely origin. If you believe this classification is incorrect and you are the original author, submit an appeal with your evidence."


# ============================================================================
# VALIDATION & HELPER FUNCTIONS
# ============================================================================

def validate_submission(data: Dict[str, Any]) -> tuple:
    """
    Validate submission input.
    
    Returns:
        (is_valid, error_message)
    """
    if not isinstance(data, dict):
        return False, "Request body must be JSON"
    
    text = data.get("text", "").strip()
    creator_id = data.get("creator_id", "").strip()
    
    if not text:
        return False, "text field is required and cannot be empty"
    
    if len(text) < 50:
        return False, "text must be at least 50 characters"
    
    if len(text) > 10000:
        return False, "text must be at most 10000 characters"
    
    if not creator_id:
        return False, "creator_id field is required and cannot be empty"
    
    if len(creator_id) > 100:
        return False, "creator_id must be at most 100 characters"
    
    return True, ""


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "healthy", "timestamp": get_current_timestamp()})


@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute;100 per day")
def submit():
    """
    Submission endpoint: Accept text content for attribution analysis.
    
    Request body:
    {
        "text": "string (50-10000 chars)",
        "creator_id": "string (1-100 chars)"
    }
    
    Response:
    {
        "content_id": "uuid",
        "attribution": "likely_human|uncertain|likely_ai",
        "confidence": 0.0-1.0,
        "label": "string",
        "signal_1_score": 0.0-1.0,
        "signal_2_score": 0.0-1.0
    }
    """
    try:
        # Get and validate input
        data = request.get_json() or {}
        is_valid, error_msg = validate_submission(data)
        
        if not is_valid:
            return jsonify({"error": error_msg}), 400
        
        text = data["text"].strip()
        creator_id = data["creator_id"].strip()
        
        # Generate unique content ID
        content_id = create_content_id()
        timestamp = get_current_timestamp()
        
        # Run both signals
        signal_1_result = assess_signal_1(text)
        signal_1_score = signal_1_result["score"]
        
        signal_2_result = assess_signal_2(text)
        signal_2_score = signal_2_result["score"]
        
        # Compute confidence and attribution
        confidence_score, attribution = compute_confidence(signal_1_score, signal_2_score)
        
        # Generate label
        label = generate_label(confidence_score, attribution)
        
        # Create audit log entry
        audit_entry = {
            "content_id": content_id,
            "timestamp": timestamp,
            "creator_id": creator_id,
            "text_length": len(text),
            "attribution": attribution,
            "confidence": round(confidence_score, 4),
            "signal_1_name": "llm_assessment",
            "signal_1_score": round(signal_1_score, 4),
            "signal_1_reasoning": signal_1_result["reasoning"],
            "signal_1_patterns": signal_1_result["patterns"],
            "signal_2_name": "stylometric",
            "signal_2_score": round(signal_2_score, 4),
            "signal_2_metrics": signal_2_result["metrics"],
            "status": "classified",
            "action": "submit"
        }
        
        # Add to audit log
        add_audit_entry(audit_entry)
        
        logger.info(f"Content {content_id} submitted - attribution: {attribution}, confidence: {confidence_score:.3f} (S1: {signal_1_score:.3f}, S2: {signal_2_score:.3f})")
        
        # Return response
        return jsonify({
            "content_id": content_id,
            "attribution": attribution,
            "confidence": round(confidence_score, 4),
            "label": label,
            "signal_1_score": round(signal_1_score, 4),
            "signal_2_score": round(signal_2_score, 4)
        }), 200
        
    except Exception as e:
        logger.error(f"Error in /submit: {e}", exc_info=True)
        return jsonify({"error": "Internal server error"}), 500


@app.route("/log", methods=["GET"])
def get_log():
    """
    Get audit log endpoint.
    
    Returns most recent audit log entries as JSON.
    Query params:
    - limit: max number of entries to return (default: 50)
    
    Response:
    {
        "entries": [ ...audit entries... ],
        "total_count": <number>
    }
    """
    try:
        limit = request.args.get("limit", 50, type=int)
        limit = max(1, min(limit, 1000))
        
        # Return most recent entries
        entries = audit_log[-limit:] if audit_log else []
        
        return jsonify({
            "entries": entries,
            "total_count": len(audit_log)
        }), 200
        
    except Exception as e:
        logger.error(f"Error in /log: {e}")
        return jsonify({"error": "Internal server error"}), 500


@app.route("/appeal", methods=["POST"])
def appeal():
    """
    Appeal endpoint: allow creators to contest a classification.

    Request body:
    {
        "content_id": "uuid",
        "creator_reasoning": "string (10-5000 chars)"
    }

    Response:
    {
        "status": "appeal_received",
        "content_id": "uuid"
    }
    """
    try:
        data = request.get_json() or {}
        content_id = str(data.get("content_id", "")).strip()
        creator_reasoning = str(data.get("creator_reasoning", "")).strip()

        if not content_id:
            return jsonify({"error": "content_id field is required"}), 400
        if len(creator_reasoning) < 10:
            return jsonify({"error": "creator_reasoning must be at least 10 characters"}), 400
        if len(creator_reasoning) > 5000:
            return jsonify({"error": "creator_reasoning must be at most 5000 characters"}), 400

        original_entry = None
        for entry in reversed(audit_log):
            if entry.get("content_id") == content_id and entry.get("action") == "submit":
                original_entry = entry
                break

        if original_entry is None:
            return jsonify({"error": "Content not found"}), 404

        original_entry["status"] = "under_review"
        original_entry["appeal_filed"] = True

        appeal_entry = {
            "content_id": content_id,
            "timestamp": get_current_timestamp(),
            "creator_id": original_entry.get("creator_id"),
            "appeal_reasoning": creator_reasoning,
            "status": "under_review",
            "action": "appeal",
            "original_attribution": original_entry.get("attribution"),
            "original_confidence": original_entry.get("confidence"),
            "original_signal_1_score": original_entry.get("signal_1_score"),
            "original_signal_2_score": original_entry.get("signal_2_score")
        }

        add_audit_entry(appeal_entry)
        save_audit_log()

        return jsonify({
            "status": "appeal_received",
            "content_id": content_id
        }), 200

    except Exception as e:
        logger.error(f"Error in /appeal: {e}", exc_info=True)
        return jsonify({"error": "Internal server error"}), 500


@app.errorhandler(429)
def handle_rate_limit(e):
    """Handle rate limit exceeded."""
    return jsonify({
        "error": "Rate limit exceeded",
        "message": "Too many requests. Maximum is 10 per minute, 100 per day."
    }), 429


@app.errorhandler(404)
def handle_not_found(e):
    """Handle 404 Not Found."""
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(500)
def handle_internal_error(e):
    """Handle 500 Internal Server Error."""
    return jsonify({"error": "Internal server error"}), 500


# ============================================================================
# Startup
# ============================================================================

if __name__ == "__main__":
    # Load audit log on startup
    load_audit_log()
    
    # Run Flask app
    app.run(debug=True, host="0.0.0.0", port=5000)
