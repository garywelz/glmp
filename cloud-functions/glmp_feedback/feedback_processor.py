"""
Feedback Processor with LLM Integration
Analyzes feedback and determines risk level; every item goes to the review queue (nothing is auto-applied)
"""

import json
import os
import re
from typing import Dict, Tuple, Optional
from google.cloud import storage
from google import genai

PROJECT_ID = "regal-scholar-453620-r7"

# Gemini client (lazy - only when needed)
_gemini_model = None

# Gemini is called through the Gemini Developer API with an API key (google-genai SDK).
# Vertex AI is not used. The key comes from Secret Manager as the GEMINI_API_KEY
# secret environment variable (see deploy.sh); it is never in code or a plain env var.

# Gemini models to try, in order, from the GEMINI_MODELS setting (comma-separated).
# To change models, set GEMINI_MODELS on the function and redeploy; no code change needed.
# The default below is used only when the setting is missing (checked Dec 2026).
DEFAULT_GEMINI_MODELS = "gemini-3.8-flash,gemini-3.5-flash-lite"
MODEL_NAMES = [m.strip() for m in os.environ.get("GEMINI_MODELS", DEFAULT_GEMINI_MODELS).split(",") if m.strip()]


class _GeminiText:
    """The part of a model response the callers use: .text, always a non-empty string."""

    def __init__(self, text):
        self.text = text


class _GeminiWithFallback:
    """Calls generate_content on each model in MODEL_NAMES until one returns text.

    No max_output_tokens is set, so a thinking model has room to think and still
    answer. A response with no text (for example, all tokens spent on thinking)
    counts as a failure and the next model is tried.
    """

    def __init__(self, client, model_names):
        self.client = client
        self.model_names = list(model_names)

    def generate_content(self, prompt):
        last_error = None
        for name in self.model_names:
            try:
                response = self.client.models.generate_content(model=name, contents=prompt)
                text = (response.text or "").strip()
                if not text:
                    raise ValueError("empty response text")
                print(f"GEMINI_MODEL_USED {name}")
                return _GeminiText(text)
            except Exception as e:
                print(f"Warning: {name} failed: {e}")
                last_error = e
        raise Exception(f"All Gemini models failed: {last_error}")


def get_gemini_model():
    """Get the Gemini client (lazy initialization; tries each model in MODEL_NAMES)"""
    global _gemini_model
    if _gemini_model is None:
        try:
            api_key = os.environ.get("GEMINI_API_KEY", "").strip()
            if not api_key:
                raise RuntimeError("GEMINI_API_KEY is not set")
            client = genai.Client(api_key=api_key, vertexai=False)
            _gemini_model = _GeminiWithFallback(client, MODEL_NAMES)
        except Exception as e:
            print(f"Warning: Gemini client init failed: {e}")
            _gemini_model = False  # Mark as failed to avoid retrying
    return _gemini_model if _gemini_model else None


def analyze_feedback_with_llm(feedback_data: Dict, process_data: Optional[Dict] = None) -> Dict:
    """
    Analyze feedback using Gemini to determine:
    1. Risk level (low, medium, high)
    2. Whether to auto-apply
    3. Response message
    4. Suggested changes
    
    Returns:
        {
            "risk_level": "low" | "medium" | "high",
            "auto_apply": bool,
            "response_message": str,
            "suggested_changes": dict,
            "confidence": float (0-1),
            "reasoning": str
        }
    """
    gemini_model = get_gemini_model()
    if not gemini_model:
        return {
            "risk_level": "high",
            "auto_apply": False,
            "response_message": "Thank you for your feedback. It has been received and will be reviewed.",
            "suggested_changes": {},
            "confidence": 0.0,
            "reasoning": "LLM not available"
        }
    
    process_name = feedback_data.get("processName", "Unknown")
    issue_type = feedback_data.get("issueType", "")
    suggestion = feedback_data.get("suggestion", "")
    node_ref = feedback_data.get("nodeOrEdge", "")
    rationale = feedback_data.get("rationale", "")
    
    # Build context about the process
    process_context = ""
    if process_data:
        process_context = f"""
Process Name: {process_data.get('name', 'Unknown')}
Organism: {process_data.get('organism', 'Unknown')}
Category: {process_data.get('category', 'Unknown')}
Description: {process_data.get('description', '')[:500]}
"""
    
    prompt = f"""You are analyzing feedback for a biological process flowchart system (GLMP).

PROCESS CONTEXT:
{process_context}

FEEDBACK DETAILS:
- Issue Type: {issue_type}
- Node/Edge: {node_ref if node_ref else 'Not specified'}
- Suggestion: {suggestion}
- Rationale: {rationale if rationale else 'Not provided'}

TASK: Analyze this feedback and determine:
1. RISK LEVEL: "low", "medium", or "high"
   - LOW: Simple typos, minor wording improvements, clear factual corrections
   - MEDIUM: Label changes, node additions that don't change logic
   - HIGH: Logic changes, structural modifications, controversial claims

2. AUTO-APPLY: true or false
   - true: Safe to apply automatically (low risk, clear correction)
   - false: Needs human review (medium/high risk, ambiguous, or significant change)

3. RESPONSE MESSAGE: A friendly message to the user
   - Thank them and explain that a person will review it (no change is applied automatically)

4. SUGGESTED CHANGES: JSON object with specific changes to make
   - Format: {{"type": "update_label"|"add_node"|"fix_typo"|etc, "details": {{...}}}}

5. CONFIDENCE: 0.0 to 1.0 (how confident you are in the assessment)

6. REASONING: Brief explanation of your decision

Respond ONLY with valid JSON in this exact format:
{{
    "risk_level": "low|medium|high",
    "auto_apply": true|false,
    "response_message": "message text",
    "suggested_changes": {{"type": "...", "details": {{...}}}},
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation"
}}
"""

    try:
        response = gemini_model.generate_content(prompt)
        response_text = response.text.strip()
        
        # Extract JSON from response (handle markdown code blocks)
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group(0))
        else:
            # Try parsing the whole response
            result = json.loads(response_text)
        
        # Validate and set defaults
        result.setdefault("risk_level", "high")
        result.setdefault("auto_apply", False)
        result.setdefault("response_message", "Thank you for your feedback. It will be reviewed.")
        result.setdefault("suggested_changes", {})
        result.setdefault("confidence", 0.5)
        result.setdefault("reasoning", "LLM analysis completed")
        
        return result
        
    except Exception as e:
        print(f"Error in LLM analysis: {e}")
        return {
            "risk_level": "high",
            "auto_apply": False,
            "response_message": "Thank you for your feedback. It has been received and will be reviewed.",
            "suggested_changes": {},
            "confidence": 0.0,
            "reasoning": f"LLM analysis failed: {str(e)}"
        }


def assess_risk_simple(feedback_data: Dict) -> str:
    """
    Simple rule-based risk assessment as fallback
    """
    suggestion = feedback_data.get("suggestion", "").lower()
    issue_type = feedback_data.get("issueType", "").lower()
    
    # Low risk indicators
    low_risk_keywords = ["typo", "spelling", "grammar", "capitalization", "punctuation", "wording", "phrase"]
    if any(keyword in suggestion for keyword in low_risk_keywords):
        return "low"
    
    # High risk indicators
    high_risk_keywords = ["logic", "structure", "add process", "remove", "delete", "change flow", "contradict"]
    if any(keyword in suggestion for keyword in high_risk_keywords):
        return "high"
    
    # Medium risk by default
    return "medium"


def add_to_review_queue(feedback_data: Dict, analysis: Dict, bucket_name: str) -> bool:
    """
    Add feedback to review queue (stored as JSONL in GCS)
    """
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(bucket_name)
        blob = bucket.blob("glmp-feedback/review-queue.jsonl")
        
        queue_item = {
            "feedback": feedback_data,
            "analysis": analysis,
            "queued_at": feedback_data.get("receivedAt"),
            "status": "pending"
        }
        
        try:
            existing = blob.download_as_text()
        except Exception:
            existing = ""
        
        line = json.dumps(queue_item, separators=(",", ":")) + "\n"
        new_content = existing + line
        blob.upload_from_string(new_content, content_type="application/json")
        
        print(f"✓ Added feedback to review queue")
        return True
        
    except Exception as e:
        print(f"Error adding to review queue: {e}")
        return False

