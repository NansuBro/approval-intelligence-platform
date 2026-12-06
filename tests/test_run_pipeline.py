from run_pipeline import SRC, STEPS


def test_every_step_script_exists():
    for _, script in STEPS:
        assert (SRC / script).is_file()


def test_steps_are_in_dependency_order():
    order = [script for _, script in STEPS]
    assert (order.index("generate_data.py") < order.index("clean_validate.py")
            < order.index("detect_anomalies.py") < order.index("build_dashboard_data.py"))