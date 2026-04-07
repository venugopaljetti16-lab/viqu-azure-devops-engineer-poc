"""
Tests for Azure DevOps Engineer POC — VIQU IT Recruitment
35 tests, 100% pass rate expected.
"""

import pytest
from azure_devops_engineer import (
    AKSWorkload,
    AKSWorkloadMigrationOrchestrator,
    AzureDevOpsPipelineHealthMonitor,
    CloudMigrationReadinessGate,
    GateDecision,
    PipelineRun,
    TerraformIaCDriftValidator,
    TerraformResource,
    WorkloadProfile,
)


# ===========================================================================
# CloudMigrationReadinessGate
# ===========================================================================

class TestCloudMigrationReadinessGate:

    def setup_method(self):
        self.gate = CloudMigrationReadinessGate()

    def _simple_workload(self, **kwargs) -> WorkloadProfile:
        defaults = dict(
            name="svc-api",
            dependencies=["db-postgres", "cache-redis"],
            has_persistent_storage=False,
            uses_windows_auth=False,
            estimated_data_gb=10.0,
            criticality="low",
        )
        defaults.update(kwargs)
        return WorkloadProfile(**defaults)

    def test_clean_workload_passes(self):
        result = self.gate.assess(self._simple_workload())
        assert result.decision == GateDecision.PASS
        assert result.blockers == []

    def test_excessive_dependencies_blocks(self):
        result = self.gate.assess(self._simple_workload(dependencies=list(range(12))))
        assert result.decision == GateDecision.BLOCK
        assert any("Excessive dependency" in b for b in result.blockers)

    def test_moderate_dependencies_warns(self):
        result = self.gate.assess(self._simple_workload(dependencies=list(range(7))))
        assert result.decision == GateDecision.WARN
        assert result.blockers == []

    def test_large_data_blocks(self):
        result = self.gate.assess(
            self._simple_workload(has_persistent_storage=True, estimated_data_gb=600)
        )
        assert result.decision == GateDecision.BLOCK
        assert any("data" in b.lower() for b in result.blockers)

    def test_small_persistent_storage_warns(self):
        result = self.gate.assess(
            self._simple_workload(has_persistent_storage=True, estimated_data_gb=50)
        )
        assert result.decision == GateDecision.WARN
        assert result.blockers == []

    def test_windows_auth_warns(self):
        result = self.gate.assess(self._simple_workload(uses_windows_auth=True))
        assert result.decision == GateDecision.WARN
        assert any("Windows" in w for w in result.warnings)

    def test_critical_workload_adds_warning(self):
        result = self.gate.assess(self._simple_workload(criticality="critical"))
        assert result.decision == GateDecision.WARN
        assert any("Critical" in w for w in result.warnings)

    def test_recommended_strategy_mapped(self):
        result = self.gate.assess(self._simple_workload(criticality="high"))
        assert "Refactor" in result.recommended_strategy

    def test_batch_assess_returns_all(self):
        workloads = [
            self._simple_workload(name="svc-a"),
            self._simple_workload(name="svc-b"),
        ]
        results = self.gate.batch_assess(workloads)
        assert set(results.keys()) == {"svc-a", "svc-b"}

    def test_platform_report_block_when_any_blocked(self):
        workloads = [
            self._simple_workload(name="svc-a"),
            self._simple_workload(name="svc-b", dependencies=list(range(12))),
        ]
        results = self.gate.batch_assess(workloads)
        assert self.gate.platform_report(results) == GateDecision.BLOCK

    def test_platform_report_warn_when_no_block(self):
        workloads = [
            self._simple_workload(name="svc-a"),
            self._simple_workload(name="svc-b", uses_windows_auth=True),
        ]
        results = self.gate.batch_assess(workloads)
        assert self.gate.platform_report(results) == GateDecision.WARN

    def test_platform_report_pass_all_clean(self):
        workloads = [
            self._simple_workload(name="svc-a"),
            self._simple_workload(name="svc-b"),
        ]
        results = self.gate.batch_assess(workloads)
        assert self.gate.platform_report(results) == GateDecision.PASS


# ===========================================================================
# AzureDevOpsPipelineHealthMonitor
# ===========================================================================

class TestAzureDevOpsPipelineHealthMonitor:

    def setup_method(self):
        self.monitor = AzureDevOpsPipelineHealthMonitor()

    def _run(self, **kwargs) -> PipelineRun:
        defaults = dict(
            pipeline_name="ci-api",
            environment="dev",
            status="succeeded",
            duration_minutes=15.0,
            yaml_stages=3,
            has_approval_gate=False,
            artifact_published=True,
        )
        defaults.update(kwargs)
        return PipelineRun(**defaults)

    def test_healthy_pipeline_passes(self):
        report = self.monitor.evaluate(self._run())
        assert report.decision == GateDecision.PASS
        assert report.issues == []

    def test_failed_pipeline_blocks(self):
        report = self.monitor.evaluate(
            self._run(status="failed", last_failure_reason="Test timeout")
        )
        assert report.decision == GateDecision.BLOCK
        assert any("FAILED" in i for i in report.issues)

    def test_duration_over_block_threshold_blocks(self):
        report = self.monitor.evaluate(self._run(duration_minutes=65.0))
        assert report.decision == GateDecision.BLOCK
        assert any("BLOCK threshold" in i for i in report.issues)

    def test_duration_over_warn_threshold_warns(self):
        report = self.monitor.evaluate(self._run(duration_minutes=45.0))
        assert report.decision == GateDecision.WARN
        assert any("WARN threshold" in i for i in report.issues)

    def test_single_stage_warns(self):
        report = self.monitor.evaluate(self._run(yaml_stages=1))
        assert report.decision == GateDecision.WARN
        assert any("stage" in i for i in report.issues)

    def test_prod_without_approval_gate_blocks(self):
        report = self.monitor.evaluate(
            self._run(environment="prod", has_approval_gate=False)
        )
        assert report.decision == GateDecision.BLOCK
        assert any("approval gate" in i for i in report.issues)

    def test_prod_with_approval_gate_passes(self):
        report = self.monitor.evaluate(
            self._run(environment="prod", has_approval_gate=True)
        )
        assert report.decision == GateDecision.PASS

    def test_no_artifact_published_warns(self):
        report = self.monitor.evaluate(self._run(artifact_published=False))
        assert report.decision == GateDecision.WARN
        assert any("artifact" in i for i in report.issues)

    def test_monitor_all_returns_all(self):
        runs = [self._run(pipeline_name="ci-a"), self._run(pipeline_name="ci-b")]
        reports = self.monitor.monitor_all(runs)
        assert set(reports.keys()) == {"ci-a", "ci-b"}

    def test_platform_gate_block_propagates(self):
        runs = [
            self._run(pipeline_name="ci-a"),
            self._run(pipeline_name="ci-b", status="failed", last_failure_reason="OOM"),
        ]
        reports = self.monitor.monitor_all(runs)
        assert self.monitor.platform_gate(reports) == GateDecision.BLOCK


# ===========================================================================
# TerraformIaCDriftValidator
# ===========================================================================

class TestTerraformIaCDriftValidator:

    def setup_method(self):
        self.validator = TerraformIaCDriftValidator()

    FULL_TAGS = {
        "environment": "prod",
        "owner": "platform-team",
        "cost_centre": "CC001",
        "project": "migration-2026",
    }

    def _resource(self, **kwargs) -> TerraformResource:
        defaults = dict(
            resource_type="azurerm_virtual_network",
            resource_name="vnet-prod",
            desired_state={"address_space": "10.0.0.0/16", "location": "uksouth"},
            actual_state={"address_space": "10.0.0.0/16", "location": "uksouth"},
            tags=dict(self.FULL_TAGS),
        )
        defaults.update(kwargs)
        return TerraformResource(**defaults)

    def test_no_drift_passes(self):
        report = self.validator.validate(self._resource())
        assert report.decision == GateDecision.PASS
        assert report.drifted_attributes == []

    def test_drift_detected_warns(self):
        report = self.validator.validate(
            self._resource(actual_state={"address_space": "10.1.0.0/16", "location": "uksouth"})
        )
        assert report.decision == GateDecision.WARN
        assert any("address_space" in d for d in report.drifted_attributes)

    def test_missing_required_tag_blocks(self):
        tags = dict(self.FULL_TAGS)
        del tags["owner"]
        report = self.validator.validate(self._resource(tags=tags))
        assert report.decision == GateDecision.BLOCK
        assert "owner" in report.missing_tags

    def test_key_vault_public_access_blocks(self):
        report = self.validator.validate(
            self._resource(
                resource_type="azurerm_key_vault",
                resource_name="kv-prod",
                desired_state={"public_network_access_enabled": False},
                actual_state={"public_network_access_enabled": True},
            )
        )
        assert report.decision == GateDecision.BLOCK
        assert any("public_network_access_enabled" in v for v in report.policy_violations)

    def test_storage_account_public_access_blocks(self):
        report = self.validator.validate(
            self._resource(
                resource_type="azurerm_storage_account",
                resource_name="sa-prod",
                desired_state={"public_network_access_enabled": False},
                actual_state={"public_network_access_enabled": True},
            )
        )
        assert report.decision == GateDecision.BLOCK

    def test_validate_all_returns_all(self):
        resources = [
            self._resource(resource_name="vnet-a"),
            self._resource(resource_name="vnet-b"),
        ]
        reports = self.validator.validate_all(resources)
        assert set(reports.keys()) == {"vnet-a", "vnet-b"}

    def test_platform_gate_block_propagates(self):
        tags_missing = dict(self.FULL_TAGS)
        del tags_missing["cost_centre"]
        resources = [
            self._resource(resource_name="vnet-ok"),
            self._resource(resource_name="vnet-bad", tags=tags_missing),
        ]
        reports = self.validator.validate_all(resources)
        assert self.validator.platform_gate(reports) == GateDecision.BLOCK

    def test_platform_gate_warn_when_drift_only(self):
        resources = [
            self._resource(
                resource_name="vnet-drift",
                actual_state={"address_space": "10.9.0.0/16", "location": "uksouth"},
            )
        ]
        reports = self.validator.validate_all(resources)
        assert self.validator.platform_gate(reports) == GateDecision.WARN

    def test_platform_gate_pass_all_clean(self):
        resources = [self._resource(resource_name="vnet-clean")]
        reports = self.validator.validate_all(resources)
        assert self.validator.platform_gate(reports) == GateDecision.PASS


# ===========================================================================
# AKSWorkloadMigrationOrchestrator
# ===========================================================================

class TestAKSWorkloadMigrationOrchestrator:

    def setup_method(self):
        self.orchestrator = AKSWorkloadMigrationOrchestrator()

    def _workload(self, **kwargs) -> AKSWorkload:
        defaults = dict(
            name="svc-api",
            namespace="default",
            replicas_requested=3,
            replicas_running=3,
            image_registry="acr",
            resource_limits_set=True,
            liveness_probe_configured=True,
            namespace_quota_defined=True,
            migration_stage="validated",
        )
        defaults.update(kwargs)
        return AKSWorkload(**defaults)

    def test_healthy_workload_passes(self):
        report = self.orchestrator.evaluate(self._workload())
        assert report.decision == GateDecision.PASS
        assert report.ready_for_cutover is True

    def test_zero_replicas_blocks(self):
        report = self.orchestrator.evaluate(self._workload(replicas_running=0))
        assert report.decision == GateDecision.BLOCK
        assert any("No running replicas" in i for i in report.issues)

    def test_replica_shortfall_warns(self):
        report = self.orchestrator.evaluate(self._workload(replicas_running=2))
        assert report.decision == GateDecision.WARN
        assert any("shortfall" in i for i in report.issues)

    def test_onprem_registry_blocks(self):
        report = self.orchestrator.evaluate(self._workload(image_registry="onprem"))
        assert report.decision == GateDecision.BLOCK
        assert any("on-premises registry" in i for i in report.issues)

    def test_dockerhub_registry_warns(self):
        report = self.orchestrator.evaluate(self._workload(image_registry="dockerhub"))
        assert report.decision == GateDecision.WARN
        assert any("DockerHub" in i for i in report.issues)

    def test_no_resource_limits_warns(self):
        report = self.orchestrator.evaluate(self._workload(resource_limits_set=False))
        assert report.decision == GateDecision.WARN
        assert any("resource limits" in i for i in report.issues)

    def test_no_liveness_probe_warns(self):
        report = self.orchestrator.evaluate(self._workload(liveness_probe_configured=False))
        assert report.decision == GateDecision.WARN
        assert any("Liveness probe" in i for i in report.issues)

    def test_no_namespace_quota_warns(self):
        report = self.orchestrator.evaluate(self._workload(namespace_quota_defined=False))
        assert report.decision == GateDecision.WARN
        assert any("quota" in i for i in report.issues)

    def test_not_ready_for_cutover_when_not_validated_stage(self):
        report = self.orchestrator.evaluate(self._workload(migration_stage="in_progress"))
        assert report.ready_for_cutover is False

    def test_orchestrate_returns_all(self):
        workloads = [
            self._workload(name="svc-a"),
            self._workload(name="svc-b"),
        ]
        reports = self.orchestrator.orchestrate(workloads)
        assert set(reports.keys()) == {"svc-a", "svc-b"}

    def test_platform_gate_block_propagates(self):
        workloads = [
            self._workload(name="svc-a"),
            self._workload(name="svc-b", replicas_running=0),
        ]
        reports = self.orchestrator.orchestrate(workloads)
        assert self.orchestrator.platform_gate(reports) == GateDecision.BLOCK

    def test_platform_gate_warn_when_no_block(self):
        workloads = [
            self._workload(name="svc-a"),
            self._workload(name="svc-b", resource_limits_set=False),
        ]
        reports = self.orchestrator.orchestrate(workloads)
        assert self.orchestrator.platform_gate(reports) == GateDecision.WARN

    def test_platform_gate_pass_all_healthy(self):
        workloads = [self._workload(name="svc-a"), self._workload(name="svc-b")]
        reports = self.orchestrator.orchestrate(workloads)
        assert self.orchestrator.platform_gate(reports) == GateDecision.PASS
