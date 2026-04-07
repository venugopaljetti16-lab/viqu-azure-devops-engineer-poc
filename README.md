# Azure DevOps Engineer POC

**Role:** Azure DevOps Engineer — Global Organisation (VIQU IT Recruitment)
**Context:** On-premises to Azure cloud migration with CI/CD pipeline automation, Terraform IaC, AKS orchestration, and YAML-driven Azure DevOps pipelines

## What It Demonstrates

Four production-grade components for Azure DevOps engineering during cloud migration:

### 1. Cloud Migration Readiness Gate
- Workload risk scoring: dependency count, persistent storage, Windows Auth, criticality
- BLOCK on excessive dependencies (>10) or large datasets (>500 GB)
- WARN on moderate complexity (risk score ≥ 10): moderate dependencies, storage, Windows Auth, critical workloads
- Recommended migration strategy mapping per workload criticality

### 2. Azure DevOps Pipeline Health Monitor
- YAML pipeline stage structure validation (minimum 2 stages enforced)
- Production approval gate enforcement: BLOCK if prod deployment has no approval gate
- Run duration thresholds: WARN (>30m), BLOCK (>60m)
- Artifact publishing check: WARN if pipeline succeeded without publishing to Azure Artifacts

### 3. Terraform IaC Drift Validator
- Desired vs actual state drift detection with per-attribute diff reporting
- Required tag enforcement: environment, owner, cost_centre, project — BLOCK on missing tags
- Security policy: BLOCK on public network access for Key Vault and Storage Accounts
- Platform-wide compliance gate rollup (PASS/WARN/BLOCK)

### 4. AKS Workload Migration Orchestrator
- Replica health: BLOCK on zero replicas, WARN on shortfall
- Image registry enforcement: BLOCK on on-premises registry, WARN on DockerHub — must use ACR
- Resource governance: WARN on missing CPU/memory limits and namespace quotas
- Cutover readiness gate: requires validated stage + ACR image + all checks passing

## Tech Stack

- **Python 3.9+** — pure Python, no external dependencies
- **pytest** — 44 tests, 100% pass rate

## Running Tests

```bash
pip install pytest
cd tests
pytest test_azure_devops_engineer.py -v
```

## Key Patterns

- On-premises to Azure migration risk assessment with workload-level PASS/WARN/BLOCK gates
- Azure DevOps YAML pipeline health monitoring with environment-specific approval enforcement
- Terraform IaC drift detection and security policy compliance for Azure resources
- AKS workload migration orchestration with ACR image promotion and cutover readiness validation
