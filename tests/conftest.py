import pytest


@pytest.fixture
def sample_csv(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text(
        "Full Name,City,Age,Phone,Joined Date\n"
        " Ali Khan ,Lahore,21,0321-1234567,12/01/2026\n"
        "Ayesha Tariq,Karachi,,0333 9876543,2026-01-15\n"
        " Ali Khan ,Lahore,21,0321-1234567,12/01/2026\n",
        encoding="utf-8")
    return path
