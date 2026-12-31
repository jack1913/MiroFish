import pytest

from app.config import Config
from app.models.project import ProjectManager
from app.services.report_agent import ReportManager
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import SimulationRunner


@pytest.fixture(autouse=True)
def keep_real_data_apart(monkeypatch, tmp_path_factory):
    """No test may read or write the user's own projects in backend/uploads."""
    folder = tmp_path_factory.mktemp("uploads")
    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(folder / "projects"))
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(folder / "reports"))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", str(folder / "simulations"))
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", str(folder / "simulations"))
    monkeypatch.setattr(Config, "OASIS_SIMULATION_DATA_DIR", str(folder / "simulations"))
