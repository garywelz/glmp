#!/bin/bash
# Deployment script for GLMP Process Suggestion Chat

set -e

PROJECT_ID="regal-scholar-453620-r7"
REGION="us-central1"
# Gemini models, tried in order. Change this line and redeploy to update models.
GEMINI_MODELS="gemini-3.8-flash,gemini-3.5-flash-lite"
# Name of the Secret Manager secret that holds the Gemini API key (Gemini Developer API, not Vertex AI).
# It is passed in when you run this script, e.g. GEMINI_API_KEY_SECRET=<secret-name> ./deploy.sh
# The function reads the key as the GEMINI_API_KEY secret env var; the key is never written here.
GEMINI_API_KEY_SECRET="${GEMINI_API_KEY_SECRET:?Set GEMINI_API_KEY_SECRET to the Secret Manager secret that holds the Gemini API key}"
FUNCTION_NAME="glmp_process_suggestion"
BUCKET_NAME="regal-scholar-453620-r7-podcast-storage"

echo "🚀 Deploying GLMP Process Suggestion Chat..."
echo ""

if [ ! -f "main.py" ]; then
    echo "❌ Error: main.py not found. Please run from cloud-functions/glmp_process_suggestion/"
    exit 1
fi

gcloud functions deploy ${FUNCTION_NAME} \
  --gen2 \
  --runtime python311 \
  --region ${REGION} \
  --source . \
  --entry-point glmp_process_suggestion \
  --trigger-http \
  --allow-unauthenticated \
  --update-env-vars "^;^PROJECT_ID=${PROJECT_ID};BUCKET_NAME=${BUCKET_NAME};GEMINI_MODELS=${GEMINI_MODELS}" \
  --update-secrets "GEMINI_API_KEY=${GEMINI_API_KEY_SECRET}:latest" \
  --timeout 540s \
  --memory 1024Mi \
  --max-instances 10 \
  --min-instances 0

echo ""
echo "✅ Deployment complete!"
echo ""



