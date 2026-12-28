#!/usr/bin/env bash
# Kisan AI — Idempotent Google Cloud Infrastructure Bootstrap (Phase 2)
# Run ONLY after verifying organizer-authorized billing/credits on PROJECT_ID.
# Never enable personal billing. Budget alerts are notifications, NOT hard spend caps.

set -euo pipefail

# 0. Fail closed: require an explicit, authorized PROJECT_ID and reject personal default CLI projects (P2-1)
if [[ -z "${PROJECT_ID:-}" ]]; then
  echo "ERROR: PROJECT_ID is required. Export PROJECT_ID=<authorized-sprint-project-id> before running infra/setup.sh." >&2
  exit 1
fi
if [[ "${PROJECT_ID}" == "static-lens-301711" ]]; then
  echo "ERROR: Refusing to provision against personal default project 'static-lens-301711'." >&2
  exit 1
fi

REGION="${REGION:-asia-south1}"
AR_REPO="${AR_REPO:-kisan-ai}"
RUN_SA_NAME="${RUN_SA_NAME:-kisan-ai-runner}"
BUILD_SA_NAME="${BUILD_SA_NAME:-kisan-ai-builder}"
RUN_SA_EMAIL="${RUN_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
BUILD_SA_EMAIL="${BUILD_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
BILLING_ACCOUNT_ID="${BILLING_ACCOUNT_ID:-}"

# 1. Verify active project accessibility before making any changes
gcloud projects describe "${PROJECT_ID}" --format="yaml(projectId,projectNumber,lifecycleState)" --quiet

# 2. Fail closed unless organizer-authorized billing is explicitly verified as enabled
BILLING_ENABLED="$(gcloud billing projects describe "${PROJECT_ID}" --format="value(billingEnabled)" --quiet)"
if [[ "${BILLING_ENABLED}" != "True" ]]; then
  echo "ERROR: Billing is not verified as enabled on project '${PROJECT_ID}' (billingEnabled='${BILLING_ENABLED}')." >&2
  echo "Refusing to enable APIs or provision cloud resources. Confirm organizer-funded billing first." >&2
  exit 1
fi

# 3. Enable required Google Cloud APIs for Cloud Run, Firestore, Secret Manager, Artifact Registry, Cloud Build, and Budgets
gcloud services enable \
  run.googleapis.com \
  firestore.googleapis.com \
  secretmanager.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  billingbudgets.googleapis.com \
  --project="${PROJECT_ID}" --quiet

# 4. Create dedicated least-privilege Cloud Run runtime service account (idempotent)
if ! gcloud iam service-accounts describe "${RUN_SA_EMAIL}" --project="${PROJECT_ID}" --quiet >/dev/null 2>&1; then
  gcloud iam service-accounts create "${RUN_SA_NAME}" \
    --display-name="Kisan AI Cloud Run Runtime SA" \
    --description="Least-privilege runtime identity for Kisan AI on Cloud Run" \
    --project="${PROJECT_ID}" --quiet
fi

# 5. Create dedicated least-privilege Cloud Build service account (idempotent)
if ! gcloud iam service-accounts describe "${BUILD_SA_EMAIL}" --project="${PROJECT_ID}" --quiet >/dev/null 2>&1; then
  gcloud iam service-accounts create "${BUILD_SA_NAME}" \
    --display-name="Kisan AI Cloud Build SA" \
    --description="Least-privilege CI/CD builder identity for Kisan AI" \
    --project="${PROJECT_ID}" --quiet
fi

# 6. Grant Firestore data access to the Cloud Run runtime service account
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${RUN_SA_EMAIL}" \
  --role="roles/datastore.user" \
  --quiet

# 7. Grant Cloud Build SA only the roles needed to write logs, push images, and deploy Cloud Run
for role in roles/logging.logWriter roles/artifactregistry.writer roles/run.developer; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${BUILD_SA_EMAIL}" \
    --role="${role}" \
    --quiet
done

# 8. Allow Cloud Build SA to act as the Cloud Run runtime SA during deployment
gcloud iam service-accounts add-iam-policy-binding "${RUN_SA_EMAIL}" \
  --member="serviceAccount:${BUILD_SA_EMAIL}" \
  --role="roles/iam.serviceAccountUser" \
  --project="${PROJECT_ID}" --quiet

# 9. Create regional Artifact Registry Docker repository in asia-south1 (idempotent)
if ! gcloud artifacts repositories describe "${AR_REPO}" --location="${REGION}" --project="${PROJECT_ID}" --quiet >/dev/null 2>&1; then
  gcloud artifacts repositories create "${AR_REPO}" \
    --location="${REGION}" \
    --repository-format="docker" \
    --description="Container images for Kisan AI" \
    --project="${PROJECT_ID}" --quiet
fi

# 10. Create Firestore Standard Native-mode database in asia-south1 (idempotent; free-tier eligible, no PITR)
if ! gcloud firestore databases describe --database="(default)" --project="${PROJECT_ID}" --quiet >/dev/null 2>&1; then
  gcloud firestore databases create \
    --database="(default)" \
    --location="${REGION}" \
    --type="firestore-native" \
    --edition="standard" \
    --project="${PROJECT_ID}" --quiet
fi

# 11. Create individual Secret Manager containers (never hardcode secret values in scripts)
for secret_name in GEMINI_API_KEY OWNER_PIN_HASH SESSION_SIGNING_KEY; do
  if ! gcloud secrets describe "${secret_name}" --project="${PROJECT_ID}" --quiet >/dev/null 2>&1; then
    gcloud secrets create "${secret_name}" \
      --replication-policy="user-managed" \
      --locations="${REGION}" \
      --project="${PROJECT_ID}" --quiet
  fi
  # 12. Scope Secret Manager access per individual secret to the Cloud Run runtime SA only
  gcloud secrets add-iam-policy-binding "${secret_name}" \
    --member="serviceAccount:${RUN_SA_EMAIL}" \
    --role="roles/secretmanager.secretAccessor" \
    --project="${PROJECT_ID}" --quiet
done

# 13. Create $5 USD budget alert at 50%, 90%, and 100% when BILLING_ACCOUNT_ID is supplied (notifications only, not a hard cap)
if [[ -n "${BILLING_ACCOUNT_ID}" ]]; then
  if ! gcloud billing budgets list --billing-account="${BILLING_ACCOUNT_ID}" --filter="displayName:kisan-ai-5usd-alert" --format="value(name)" --quiet | grep -q .; then
    gcloud billing budgets create \
      --billing-account="${BILLING_ACCOUNT_ID}" \
      --display-name="kisan-ai-5usd-alert" \
      --budget-amount="5USD" \
      --filter-projects="projects/${PROJECT_ID}" \
      --threshold-rule="percent=0.5" \
      --threshold-rule="percent=0.9" \
      --threshold-rule="percent=1.0" \
      --quiet
  fi
else
  echo "INFO: BILLING_ACCOUNT_ID not set — skipped budget alert creation. Re-run with organizer BILLING_ACCOUNT_ID to attach 50%/90%/100% alerts."
fi

echo "Kisan AI infra bootstrap completed for project=${PROJECT_ID}, region=${REGION}."
echo "Next: add secret versions manually via 'gcloud secrets versions add <SECRET> --data-file=- --project=${PROJECT_ID}'."
