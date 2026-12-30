import pytest

import idioma


@pytest.fixture(autouse=True)
def en_espanol():
    """El idioma es de toda la app: cada prueba empieza en español."""
    idioma.poner("es")
    yield
    idioma.poner("es")
