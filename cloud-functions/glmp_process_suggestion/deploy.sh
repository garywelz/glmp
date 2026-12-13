#!/bin/bash
# Deployment script for GLMP Process Suggestion Chat

set -e

PROJECT_ID="regal-scholar-453620-r7"
REGION="us-central1"
# Gemini models, tried in order. Change this line and redeploy to update models.
GEMINI_MODELS="gemini-3.8-flash,gemini-3.5-flash-lite"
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
  --timeout 540s \
  --memory 1024Mi \
  --max-instances 10 \
  --min-instances 0

echo ""
echo "✅ Deployment complete!"
echo ""



