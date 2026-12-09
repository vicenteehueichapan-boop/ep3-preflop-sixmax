import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    settings = Settings(database_url='sqlite:///' + str(tmp_path/'test.db'), jwt_secret='test-secret-'*5,
        demo_password='testing-password-12345', rate_limit=1000)
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


# Trazabilidad: cada prueba pertenece a un paso del proceso de testeo de 10 pasos
# (ver docs/TESTING_10_PASOS.md). Ejecutar un paso: pytest -m seguridad
STEPS = {
    "datos": [
        "test_169_unique_classes", "test_data_partitions_disjoint", "test_range_boundaries_and_intervals",
        "test_dataset_schema_and_volume", "test_dataset_has_no_nulls_duplicates_or_unknown_values",
        "test_labels_match_the_versioned_policy", "test_split_sizes_and_class_coverage"],
    "unitarias": [
        "test_policy_known_decisions", "test_normalization_and_suit_equivalence", "test_duplicate_cards_rejected",
        "test_invalid_cards_rejected", "test_pot_and_bb_contribution", "test_open_sb_pot", "test_out_of_turn_rejected",
        "test_unsupported_bb_walk_rejected", "test_invalid_model_scores_rejected", "test_production_rejects_local_substitutions",
        "test_http_inference_backend_uses_sagemaker_contract", "test_sagemaker_container_ping_and_invocations"],
    "modelo": [
        "test_trained_model_and_metrics", "test_model_beats_baseline_on_held_out_test",
        "test_model_artifact_integrity_and_version", "test_model_never_returns_call_outside_bb_defense"],
    "integracion": [
        "test_real_local_inference_and_persistence", "test_event_idempotence", "test_durable_outbox_without_broker",
        "test_worker_counts_processed_duplicate_and_retry", "test_http_requests_use_route_template_not_ids",
        "test_prediction_and_inference_latency_are_counted", "test_readiness_reports_each_dependency"],
    "funcionales": [
        "test_api_duplicate_cards", "test_api_invalid_sequence", "test_comparison_explains_position_changes",
        "test_openapi_and_health", "test_guest_session_opens_table_without_credentials", "test_guest_reload_reuses_history",
        "test_coach_sees_aggregates_across_students"],
    "seguridad": [
        "test_login_invalid_credentials", "test_anonymous_rejected", "test_user_isolation", "test_rate_limit",
        "test_guest_browsers_do_not_share_histories", "test_guest_cookie_rejects_cross_origin_writes",
        "test_guest_tampered_cookie_is_rejected_and_replaced", "test_guest_session_creation_rate_limit",
        "test_guest_has_no_password_login", "test_anonymous_gets_401", "test_student_guest_gets_403",
        "test_student_account_gets_403", "test_coach_account_absent_without_password",
        "test_security_headers_on_app_and_docs"],
    "resiliencia": [
        "test_endpoint_failure_no_fabricated_analysis", "test_readiness_during_scaling_requires_serving_capacity",
        "test_inference_failure_is_counted_and_returns_503"],
}
STEP_OF = {name: step for step, names in STEPS.items() for name in names}


def pytest_configure(config):
    for step in STEPS:
        config.addinivalue_line("markers", f"{step}: paso '{step}' del proceso de testeo")


def pytest_collection_modifyitems(config, items):
    missing = []
    for item in items:
        step = STEP_OF.get(item.originalname)
        if step is None:
            missing.append(item.nodeid)
        else:
            item.add_marker(getattr(pytest.mark, step))
    if missing:
        raise pytest.UsageError("Pruebas sin paso asignado en tests/conftest.py: " + ", ".join(missing))
