#!/usr/bin/env bash
# Clear leave requests, notifications and the audit trail so the demo starts from a clean state.
set -euo pipefail
docker exec -i hr-assistant-db psql -U hr_user -d hr_assistant \
  -c "TRUNCATE leave_requests, audit_events, notifications RESTART IDENTITY;"
