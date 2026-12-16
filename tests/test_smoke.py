import app


def test_package_is_importable() -> None:
    assert app.__version__ == "0.1.0"
