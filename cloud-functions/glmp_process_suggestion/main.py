"""
Cloud Function for Process Suggestion Chat
Handles interactive chat to clarify process suggestions and generate processes
"""

import json
import os
import re
from datetime import datetime, timezone
from flask import Request
from google.cloud import storage
from google import genai

PROJECT_ID = "regal-scholar-453620-r7"
BUCKET_NAME = "regal-scholar-453620-r7-podcast-storage"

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
    global gemini_model
    if gemini_model is None:
        try:
            api_key = os.environ.get("GEMINI_API_KEY", "").strip()
            if not api_key:
                raise RuntimeError("GEMINI_API_KEY is not set")
            client = genai.Client(api_key=api_key, vertexai=False)
            gemini_model = _GeminiWithFallback(client, MODEL_NAMES)
        except Exception as e:
            print(f"Warning: Gemini client init failed: {e}")
            gemini_model = False  # Mark as failed to avoid retrying
    return gemini_model if gemini_model else None

# Initialize model variable
gemini_model = None

storage_client = storage.Client()


def _safe_name(value, fallback: str) -> str:
    """Letters, digits, - and _ only, at most 80 characters, for use in a storage path."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", str(value or "")).strip("_")[:80]
    return cleaned or fallback


def glmp_process_suggestion(request: Request):
    """HTTP Cloud Function to handle process suggestion chat.

    Review-only: an approved suggestion is saved to the review queue
    (glmp-process-suggestions/pending/). It never changes the published
    collection (glmp-v2/processes/ or glmp-v2/metadata.json); a person adds
    reviewed processes to the collection separately.
    """
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS, GET",
        "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Requested-With",
        "Access-Control-Max-Age": "3600",
    }

    if request.method == "OPTIONS":
        return ("", 204, cors_headers)

    if request.method != "POST":
        return (json.dumps({"error": "POST only"}), 405, cors_headers)

    try:
        data = request.get_json(silent=True) or {}
    except Exception:
        return (json.dumps({"error": "Invalid JSON"}), 400, cors_headers)

    session_id = data.get("sessionId")
    action = data.get("action")
    
    if action == "approve":
        # Generate the process
        return handle_approval(data, cors_headers)
    else:
        # Handle chat message
        return handle_chat_message(data, cors_headers)


def handle_chat_message(data: dict, cors_headers: dict):
    """Handle a chat message and respond with clarification or process description"""
    session_id = data.get("sessionId")
    message = data.get("message", "").strip()
    current_suggestion = data.get("currentSuggestion")
    
    if not message:
        return (json.dumps({"error": "Message required"}), 400, cors_headers)
    
    gemini_model = get_gemini_model()
    if not gemini_model:
        return (json.dumps({
            "type": "error",
            "message": "AI service temporarily unavailable. Please try again later."
        }), 500, cors_headers)
    
    # Load conversation history from session
    conversation = load_conversation(session_id)
    conversation.append({"role": "user", "content": message})
    
    # Build prompt for LLM
    if current_suggestion:
        # We have a process description, just need to confirm
        prompt = f"""You are helping a user suggest a biological process for the GLMP collection.

Current process suggestion:
- Name: {current_suggestion.get('name', 'Unknown')}
- Organism: {current_suggestion.get('organism', 'Unknown')}
- Category: {current_suggestion.get('category', 'Unknown')}
- Description: {current_suggestion.get('description', '')}

User just said: "{message}"

If the user is confirming/approving, respond with "APPROVE" and the process is ready.
If the user wants changes, ask what they'd like to modify.
If unclear, ask for clarification.

Respond in a friendly, conversational way."""
    else:
        # Build conversation context
        context = "\n".join([f"{msg['role']}: {msg['content']}" for msg in conversation[-5:]])
        
        prompt = f"""You are helping a user suggest a biological process for the GLMP collection.

Conversation so far:
{context}

Your task:
1. Ask clarifying questions to understand:
   - What specific biological process?
   - Which organism? (E. coli, S. cerevisiae, human, etc.)
   - What category? (Gene Regulation, Metabolism, Stress Response, etc.)
   - Any specific aspects to focus on?

2. Once you have enough information, propose a complete process description in this format:
   PROCESS_READY:
   Name: [Process Name]
   Organism: [Organism]
   Category: [Category]
   Description: [2-3 sentence detailed description]

3. Keep questions concise and friendly. Ask one question at a time if possible.

User's latest message: "{message}"

Respond naturally, as if having a conversation."""
    
    try:
        model = get_gemini_model()
        if not model:
            raise Exception("No Gemini model available")
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        
        # Check if process is ready
        if "PROCESS_READY:" in response_text or current_suggestion:
            # Extract or use current process
            if "PROCESS_READY:" in response_text:
                process = extract_process_from_response(response_text)
            else:
                process = current_suggestion
            
            if process:
                # Save conversation
                conversation.append({"role": "assistant", "content": response_text})
                save_conversation(session_id, conversation)
                
                return (json.dumps({
                    "type": "process_ready",
                    "message": "I've prepared a process description based on our conversation. Please review it below and let me know if you'd like to approve it or make changes.",
                    "process": process
                }), 200, cors_headers)
        
        # Still clarifying
        conversation.append({"role": "assistant", "content": response_text})
        save_conversation(session_id, conversation)
        
        return (json.dumps({
            "type": "clarification",
            "message": response_text
        }), 200, cors_headers)
        
    except Exception as e:
        print(f"Error in chat: {e}")
        return (json.dumps({
            "type": "error",
            "message": f"Sorry, I encountered an error: {str(e)}"
        }), 500, cors_headers)


def extract_process_from_response(response_text: str) -> dict:
    """Extract process details from LLM response"""
    try:
        lines = response_text.split('\n')
        process = {}
        
        for line in lines:
            if line.startswith('Name:'):
                process['name'] = line.split('Name:')[1].strip()
            elif line.startswith('Organism:'):
                process['organism'] = line.split('Organism:')[1].strip()
            elif line.startswith('Category:'):
                process['category'] = line.split('Category:')[1].strip()
            elif line.startswith('Description:'):
                process['description'] = line.split('Description:')[1].strip()
        
        # If we didn't get all fields, try to infer
        if not process.get('name'):
            # Try to extract from first line after PROCESS_READY
            parts = response_text.split('PROCESS_READY:')
            if len(parts) > 1:
                first_line = parts[1].split('\n')[0].strip()
                if ':' in first_line:
                    process['name'] = first_line.split(':', 1)[1].strip()
        
        # Defaults if missing
        process.setdefault('organism', 'E. coli')
        process.setdefault('category', 'Metabolic Pathway')
        
        if process.get('name') and process.get('description'):
            return process
        return None
        
    except Exception as e:
        print(f"Error extracting process: {e}")
        return None


def handle_approval(data: dict, cors_headers: dict):
    """Handle process approval and generate the full process JSON"""
    process = data.get("process")
    session_id = data.get("sessionId")
    
    if not process:
        return (json.dumps({"error": "Process data required"}), 400, cors_headers)
    
    gemini_model = get_gemini_model()
    if not gemini_model:
        return (json.dumps({"error": "AI service unavailable"}), 500, cors_headers)
    
    try:
        # Generate full process using ProcessGenerator logic
        process_json = generate_process_json(process)
        
        if not process_json:
            return (json.dumps({"error": "Failed to generate process"}), 500, cors_headers)
        
        # Save to the review queue only. Each file gets a new timestamped name,
        # so nothing existing is overwritten, and the published collection is untouched.
        process_id = _safe_name(process_json.get("id") or f"{process.get('organism', '')}_{process.get('name', '')}", "suggested_process")
        process_json["verified"] = False
        process_json["reviewStatus"] = "pending_review"
        process_json["suggestedVia"] = "glmp_process_suggestion"
        process_json["sessionId"] = _safe_name(session_id, "no_session")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        file_path = f"glmp-process-suggestions/pending/{process_id}-{stamp}.json"
        bucket = storage_client.bucket(BUCKET_NAME)
        blob = bucket.blob(file_path)
        blob.upload_from_string(
            json.dumps(process_json, indent=2),
            content_type="application/json",
            if_generation_match=0,
        )
        
        return (json.dumps({
            "status": "pending_review",
            "processId": process_id,
            "message": "Draft saved for review. It is not in the GLMP collection until a person reviews it."
        }), 200, cors_headers)
        
    except Exception as e:
        print(f"Error generating process: {e}")
        return (json.dumps({"error": str(e)}), 500, cors_headers)


def generate_process_json(process: dict) -> dict:
    """Generate full process JSON using Gemini"""
    name = process.get("name", "")
    organism = process.get("organism", "E. coli")
    category = process.get("category", "Metabolic Pathway")
    description = process.get("description", "")
    
    prompt = f"""You are a biological process expert. Generate a detailed biological process flowchart in JSON format.

PROCESS DETAILS:
- Name: {name}
- Organism: {organism}
- Category: {category}
- Description: {description}

REQUIREMENTS:
1. Create a Mermaid flowchart with 30-50 unique nodes (use IDs: A, B, C, ..., AA, AB, etc.)
2. Identify all logic gates:
   - OR gates: Single input, binary yes/no decision (diamond shape)
   - AND gates: Multiple inputs converging (diamond shape with multiple arrows in)
3. Apply 7-color scheme:
   - Red (#ff6b6b): Triggers & Inputs
   - Yellow (#ffd43b): Structures & Objects (proteins, enzymes)
   - Green (#51cf66): Processing & Operations
   - Blue (#74c0fc): Intermediates & States
   - Orange (#ff9f43): OR Logic Gates (diamonds)
   - Lavender (#b4b4dc): AND Logic Gates (diamonds)
   - Violet (#b197fc): Products & Outputs
4. Style EVERY node explicitly
5. Include 3-5 scientific citations with PubMed IDs
6. Add scientific accuracy statement
7. Count nodes and logic gates

Generate ONLY valid JSON matching this exact schema:
{{
  "id": "organism_process_name",
  "name": "Process Name",
  "organism": "Organism",
  "category": "Category",
  "description": "Detailed description",
  "scientificAccuracy": "Statement about validation",
  "complexity": {{
    "nodes": 0,
    "uniqueIdentifiers": true,
    "colorCoded": true,
    "detailLevel": "detailed",
    "logicGates": {{"orGates": 0, "andGates": 0, "total": 0}}
  }},
  "colorScheme": {{
    "red": {{"hex": "#ff6b6b", "category": "Triggers & Inputs", "description": "..."}},
    "yellow": {{"hex": "#ffd43b", "category": "Structures & Objects", "description": "..."}},
    "green": {{"hex": "#51cf66", "category": "Processing & Operations", "description": "..."}},
    "blue": {{"hex": "#74c0fc", "category": "Intermediates & States", "description": "..."}},
    "orange": {{"hex": "#ff9f43", "category": "OR Logic Gates", "description": "..."}},
    "lavender": {{"hex": "#b4b4dc", "category": "AND Logic Gates", "description": "..."}},
    "violet": {{"hex": "#b197fc", "category": "Products & Outputs", "description": "..."}}
  }},
  "mermaid": "graph TD\\n...",
  "sources": [{{"authors": "...", "title": "...", "journal": "...", "year": "...", "pmid": "..."}}],
  "created": "{datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
  "verified": false
}}

Generate the complete JSON now:"""

    try:
        model = get_gemini_model()
        if not model:
            return None
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        
        # Extract JSON
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0]
        
        process_data = json.loads(response_text.strip())
        
        # Ensure ID is set correctly
        if not process_data.get("id"):
            process_data["id"] = f"{organism.lower().replace(' ', '_').replace('.', '')}_{name.lower().replace(' ', '_')}"
        
        return process_data
        
    except Exception as e:
        print(f"Error generating process JSON: {e}")
        return None


def load_conversation(session_id: str) -> list:
    """Load conversation history from GCS"""
    try:
        bucket = storage_client.bucket(BUCKET_NAME)
        blob = bucket.blob(f"glmp-process-suggestions/sessions/{_safe_name(session_id, 'no_session')}.json")
        if blob.exists():
            content = blob.download_as_text()
            data = json.loads(content)
            return data.get("conversation", [])
    except Exception:
        pass
    return []


def save_conversation(session_id: str, conversation: list):
    """Save conversation history to GCS"""
    try:
        bucket = storage_client.bucket(BUCKET_NAME)
        blob = bucket.blob(f"glmp-process-suggestions/sessions/{_safe_name(session_id, 'no_session')}.json")
        data = {
            "sessionId": session_id,
            "conversation": conversation,
            "lastUpdated": datetime.now(timezone.utc).isoformat()
        }
        blob.upload_from_string(
            json.dumps(data, indent=2),
            content_type="application/json"
        )
    except Exception as e:
        print(f"Error saving conversation: {e}")
