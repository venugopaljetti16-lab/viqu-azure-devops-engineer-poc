"""
Azure DevOps Engineer POC — VIQU IT Recruitment

Four production-grade components for on-premises to Azure cloud migration:
1. CloudMigrationReadinessGate — pre-migration dependency and risk assessment
2. AzureDevOpsPipelineHealthMonitor — pipeline health and YAML quality checks
3. TerraformIaCDriftValidator — drift detection and resource compliance for Azure
4. AKSWorkloadMigrationOrchestrator — workload migration sequencing and validation
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class GateDecision(Enum):
    PASS = "PASS"
    WARN = "WARN"
    BLOCK = "BLOCK"


# ---------------------------------------------------------------------------
# 1. Cloud Migration Readiness Gate
# ---------------------------------------------------------------------------

@dataclass
class WorkloadProfile:
    name: str
    dependencies: List[str]
    has_persistent_storage: bool
    uses_windows_auth: bool
    estimated_data_gb: float
    criticality: str  # low / medium / high / critical


@dataclass
class MigrationReadinessResult:
    workload: str
    decision: GateDecision
    risk_score: int
    blockers: List[str]
    warnings: List[str]
    recommended_strategy: str


class CloudMigrationReadinessGate:
    """
    Assesses on-premises workloads for Azure migration readiness.
    Evaluates dependencies, storage, auth, data volume, and criticality.
    """

    STRATEGY_MAP = {
        "low": "Rehost (Lift-and-Shift to AKS)",
        "medium": "Replatform (containerise + AKS)",
        "high": "Refactor (microservices + Azure DevOps CI/CD)",
        "critical": "Phased migration with parallel-run period",
    }

    def assess(self, workload: WorkloadProfile) -> MigrationReadinessResult:
        blockers: List[str] = []
        warnings: List[str] = []
        risk_score = 0

        # Dependency complexity
        if len(workload.dependencies) > 10:
            blockers.append(
                f"Excessive dependency count ({len(workload.dependencies)}) — "
                "dependency mapping required before migration"
            )
            risk_score += 30
        elif len(workload.dependencies) > 5:
            warnings.append(
                f"Moderate dependencies ({len(workload.dependencies)}) — "
                "verify all have Azure equivalents"
            )
            risk_score += 10

        # Persistent storage
        if workload.has_persistent_storage:
            if workload.estimated_data_gb > 500:
                blockers.append(
                    f"Large persistent dataset ({workload.estimated_data_gb} GB) — "
                    "requires Azure Migrate data transfer planning"
                )
                risk_score += 25
            else:
                warnings.append(
                    "Persistent storage detected — plan Azure Disk/Files mapping"
                )
                risk_score += 10

        # Windows auth
        if workload.uses_windows_auth:
            warnings.append(
                "Windows Authentication in use — evaluate Azure AD / Managed Identity replacement"
            )
            risk_score += 15

        # Criticality
        if workload.criticality == "critical":
            risk_score += 20
            warnings.append(
                "Critical workload — parallel-run period mandatory before cutover"
            )
        elif workload.criticality == "high":
            risk_score += 10

        # Gate decision
        if blockers:
            decision = GateDecision.BLOCK
        elif risk_score >= 10:
            decision = GateDecision.WARN
        else:
            decision = GateDecision.PASS

        return MigrationReadinessResult(
            workload=workload.name,
            decision=decision,
            risk_score=risk_score,
            blockers=blockers,
            warnings=warnings,
            recommended_strategy=self.STRATEGY_MAP.get(workload.criticality, "Rehost"),
        )

    def batch_assess(
        self, workloads: List[WorkloadProfile]
    ) -> Dict[str, MigrationReadinessResult]:
        return {w.name: self.assess(w) for w in workloads}

    def platform_report(
        self, results: Dict[str, MigrationReadinessResult]
    ) -> GateDecision:
        """Overall platform migration gate decision."""
        if any(r.decision == GateDecision.BLOCK for r in results.values()):
            return GateDecision.BLOCK
        if any(r.decision == GateDecision.WARN for r in results.values()):
            return GateDecision.WARN
        return GateDecision.PASS


# ---------------------------------------------------------------------------
# 2. Azure DevOps Pipeline Health Monitor
# ---------------------------------------------------------------------------

@dataclass
class PipelineRun:
    pipeline_name: str
    environment: str  # dev / staging / prod
    status: str  # succeeded / failed / cancelled / running
    duration_minutes: float
    yaml_stages: int
    has_approval_gate: bool
    artifact_published: bool
    last_failure_reason: Optional[str] = None


@dataclass
class PipelineHealthReport:
    pipeline_name: str
    decision: GateDecision
    issues: List[str]
    metrics: Dict[str, object]


class AzureDevOpsPipelineHealthMonitor:
    """
    Monitors Azure DevOps YAML pipeline health across environments.
    Checks stage structure, approval gates, artifact publishing, and run duration.
    """

    MAX_DURATION_WARN = 30.0   # minutes
    MAX_DURATION_BLOCK = 60.0  # minutes
    MIN_STAGES = 2

    def evaluate(self, run: PipelineRun) -> PipelineHealthReport:
        issues: List[str] = []
        decision = GateDecision.PASS

        # Failed pipeline
        if run.status == "failed":
            reason = run.last_failure_reason or "unknown"
            issues.append(f"Pipeline FAILED — reason: {reason}")
            decision = GateDecision.BLOCK

        # Duration checks
        if run.duration_minutes > self.MAX_DURATION_BLOCK:
            issues.append(
                f"Pipeline duration {run.duration_minutes:.1f}m exceeds BLOCK threshold "
                f"({self.MAX_DURATION_BLOCK}m)"
            )
            decision = GateDecision.BLOCK
        elif run.duration_minutes > self.MAX_DURATION_WARN:
            issues.append(
                f"Pipeline duration {run.duration_minutes:.1f}m exceeds WARN threshold "
                f"({self.MAX_DURATION_WARN}m)"
            )
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        # YAML stage structure
        if run.yaml_stages < self.MIN_STAGES:
            issues.append(
                f"Only {run.yaml_stages} YAML stage(s) — multi-stage pipeline "
                "with environment promotion required"
            )
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        # Approval gate for production
        if run.environment == "prod" and not run.has_approval_gate:
            issues.append("Production deployment missing approval gate — BLOCK")
            decision = GateDecision.BLOCK

        # Artifact publishing
        if not run.artifact_published and run.status == "succeeded":
            issues.append("Pipeline succeeded but no artifact published to Azure Artifacts")
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        return PipelineHealthReport(
            pipeline_name=run.pipeline_name,
            decision=decision,
            issues=issues,
            metrics={
                "environment": run.environment,
                "status": run.status,
                "duration_minutes": run.duration_minutes,
                "yaml_stages": run.yaml_stages,
                "has_approval_gate": run.has_approval_gate,
                "artifact_published": run.artifact_published,
            },
        )

    def monitor_all(
        self, runs: List[PipelineRun]
    ) -> Dict[str, PipelineHealthReport]:
        return {r.pipeline_name: self.evaluate(r) for r in runs}

    def platform_gate(
        self, reports: Dict[str, PipelineHealthReport]
    ) -> GateDecision:
        if any(r.decision == GateDecision.BLOCK for r in reports.values()):
            return GateDecision.BLOCK
        if any(r.decision == GateDecision.WARN for r in reports.values()):
            return GateDecision.WARN
        return GateDecision.PASS


# ---------------------------------------------------------------------------
# 3. Terraform IaC Drift Validator
# ---------------------------------------------------------------------------

@dataclass
class TerraformResource:
    resource_type: str
    resource_name: str
    desired_state: Dict[str, object]
    actual_state: Dict[str, object]
    tags: Dict[str, str]


@dataclass
class DriftReport:
    resource_name: str
    decision: GateDecision
    drifted_attributes: List[str]
    missing_tags: List[str]
    policy_violations: List[str]


REQUIRED_TAGS = {"environment", "owner", "cost_centre", "project"}


class TerraformIaCDriftValidator:
    """
    Validates Terraform IaC drift and compliance for Azure resources.
    Detects state drift, enforces required tags, and checks security policies.
    """

    SENSITIVE_TYPES = {"azurerm_key_vault", "azurerm_storage_account"}
    PUBLIC_ACCESS_FORBIDDEN = {"public_network_access_enabled": True}

    def validate(self, resource: TerraformResource) -> DriftReport:
        drifted: List[str] = []
        missing_tags: List[str] = []
        violations: List[str] = []

        # Drift detection
        for key, desired_val in resource.desired_state.items():
            actual_val = resource.actual_state.get(key)
            if actual_val != desired_val:
                drifted.append(
                    f"{key}: desired={desired_val!r}, actual={actual_val!r}"
                )

        # Tag compliance
        for tag in REQUIRED_TAGS:
            if tag not in resource.tags:
                missing_tags.append(tag)

        # Security policy — sensitive resources must not have public access
        if resource.resource_type in self.SENSITIVE_TYPES:
            for attr, forbidden_val in self.PUBLIC_ACCESS_FORBIDDEN.items():
                if resource.actual_state.get(attr) == forbidden_val:
                    violations.append(
                        f"{resource.resource_type}/{resource.resource_name}: "
                        f"{attr} must NOT be {forbidden_val!r}"
                    )

        # Gate decision
        if violations or missing_tags:
            decision = GateDecision.BLOCK
        elif drifted:
            decision = GateDecision.WARN
        else:
            decision = GateDecision.PASS

        return DriftReport(
            resource_name=resource.resource_name,
            decision=decision,
            drifted_attributes=drifted,
            missing_tags=missing_tags,
            policy_violations=violations,
        )

    def validate_all(
        self, resources: List[TerraformResource]
    ) -> Dict[str, DriftReport]:
        return {r.resource_name: self.validate(r) for r in resources}

    def platform_gate(
        self, reports: Dict[str, DriftReport]
    ) -> GateDecision:
        if any(r.decision == GateDecision.BLOCK for r in reports.values()):
            return GateDecision.BLOCK
        if any(r.decision == GateDecision.WARN for r in reports.values()):
            return GateDecision.WARN
        return GateDecision.PASS


# ---------------------------------------------------------------------------
# 4. AKS Workload Migration Orchestrator
# ---------------------------------------------------------------------------

@dataclass
class AKSWorkload:
    name: str
    namespace: str
    replicas_requested: int
    replicas_running: int
    image_registry: str  # onprem / acr / dockerhub
    resource_limits_set: bool
    liveness_probe_configured: bool
    namespace_quota_defined: bool
    migration_stage: str  # pending / in_progress / validated / cutover


@dataclass
class AKSMigrationReport:
    workload: str
    decision: GateDecision
    issues: List[str]
    migration_stage: str
    ready_for_cutover: bool


class AKSWorkloadMigrationOrchestrator:
    """
    Orchestrates workload migration to AKS.
    Validates replica health, ACR image migration, resource governance, and cutover readiness.
    """

    VALID_STAGES = ["pending", "in_progress", "validated", "cutover"]

    def evaluate(self, workload: AKSWorkload) -> AKSMigrationReport:
        issues: List[str] = []
        decision = GateDecision.PASS
        ready_for_cutover = False

        # Replica health
        if workload.replicas_running == 0:
            issues.append(
                f"No running replicas ({workload.replicas_running}/"
                f"{workload.replicas_requested}) — workload not healthy"
            )
            decision = GateDecision.BLOCK
        elif workload.replicas_running < workload.replicas_requested:
            issues.append(
                f"Replica shortfall: {workload.replicas_running}/"
                f"{workload.replicas_requested} running"
            )
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        # Image registry — must use ACR for production AKS
        if workload.image_registry == "onprem":
            issues.append(
                "Image still on on-premises registry — must be pushed to ACR before cutover"
            )
            decision = GateDecision.BLOCK
        elif workload.image_registry == "dockerhub":
            issues.append(
                "Image on DockerHub — recommend mirroring to ACR for reliability and security"
            )
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        # Resource limits
        if not workload.resource_limits_set:
            issues.append(
                "CPU/memory resource limits not set — required for namespace quota enforcement"
            )
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        # Liveness probe
        if not workload.liveness_probe_configured:
            issues.append(
                "Liveness probe not configured — AKS cannot self-heal unhealthy pods"
            )
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        # Namespace quota
        if not workload.namespace_quota_defined:
            issues.append(
                "Namespace resource quota not defined — workload may consume unlimited cluster resources"
            )
            if decision == GateDecision.PASS:
                decision = GateDecision.WARN

        # Cutover readiness
        if (
            decision == GateDecision.PASS
            and workload.migration_stage == "validated"
            and workload.image_registry == "acr"
        ):
            ready_for_cutover = True

        return AKSMigrationReport(
            workload=workload.name,
            decision=decision,
            issues=issues,
            migration_stage=workload.migration_stage,
            ready_for_cutover=ready_for_cutover,
        )

    def orchestrate(
        self, workloads: List[AKSWorkload]
    ) -> Dict[str, AKSMigrationReport]:
        return {w.name: self.evaluate(w) for w in workloads}

    def platform_gate(
        self, reports: Dict[str, AKSMigrationReport]
    ) -> GateDecision:
        if any(r.decision == GateDecision.BLOCK for r in reports.values()):
            return GateDecision.BLOCK
        if any(r.decision == GateDecision.WARN for r in reports.values()):
            return GateDecision.WARN
        return GateDecision.PASS
