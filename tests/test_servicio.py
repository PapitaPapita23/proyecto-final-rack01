import pytest
from fastapi.testclient import TestClient

from servicio.app import app
from servicio.reglas import es_alerta

FICHA = {"equipo_id": "RACK-01", "ubicacion": "LAB-02", "cola_atencion": "Soporte de infraestructura"}
PROPUESTA = {"equipo_id": "RACK-01", "temperatura_c": 31.2, "resumen": "RACK-01 supera el umbral.",
             "cola_atención": "Soporte de infraestructura"}
BASE = "/api/incidentes/INC-001"


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("RUTA_BD", str(tmp_path / "prueba.db"))
    return TestClient(app)


def enviar(api, temperatura, lectura="LEC-001", equipo="RACK-01"):
    return api.post("/api/lecturas", json={
        "lectura_id": lectura, "equipo_id": equipo, "temperatura_c": temperatura,
        "fecha_hora": "2026-12-01T10:00:00-05:00"})


def decidir(api, decision):
    return api.post(f"{BASE}/decision", json={"aprobador": "Prueba automatica", "decision": decision})


def test_30_grados_no_dispara_alerta(api):
    assert es_alerta(30.0, 30) is False
    assert enviar(api, 30.0).json()["incidente_id"] is None
    assert len(api.get("/api/lecturas").json()) == 1


def test_31_2_grados_si_dispara_alerta(api):
    assert es_alerta(31.2, 30) is True
    assert enviar(api, 31.2).json()["incidente_id"] == "INC-001"


def test_p01_27_grados_solo_queda_en_historial(api):
    assert enviar(api, 27.0).status_code == 201
    assert len(api.get("/api/lecturas").json()) == 1
    assert api.get("/api/incidentes").json() == []


def test_cinco_lecturas_generan_un_solo_incidente(api):
    for n, temperatura in enumerate([26.8, 27.0, 29.5, 30.0, 31.2], 1):
        enviar(api, temperatura, f"LEC-{n:03d}")
    assert len(api.get("/api/lecturas").json()) == 5
    assert [i["lectura_id"] for i in api.get("/api/incidentes").json()] == ["LEC-005"]


def test_reintento_no_duplica_y_cambio_de_datos_se_rechaza(api):
    enviar(api, 31.2)
    assert enviar(api, 31.2).json()["duplicada"] is True
    assert len(api.get("/api/incidentes").json()) == 1
    assert enviar(api, 35.0).status_code == 409


def test_dos_alertas_conservan_su_propia_lectura(api):
    enviar(api, 31.2, "LEC-A")
    enviar(api, 32.0, "LEC-B")
    pares = {i["incidente_id"]: i["lectura_id"] for i in api.get("/api/incidentes").json()}
    assert pares == {"INC-001": "LEC-A", "INC-002": "LEC-B"}


def test_flujo_completo_mantiene_los_ids(api):
    enviar(api, 31.2)
    assert api.post(f"{BASE}/ficha", json=FICHA).status_code == 200
    assert api.post(f"{BASE}/propuesta", json=PROPUESTA).status_code == 200
    assert api.post(f"{BASE}/ticket").status_code == 409  # todavia no hay aprobacion
    decidir(api, "aprobar")
    final = api.post(f"{BASE}/ticket").json()
    assert final["ticket"]["ticket_id"] == "TCK-001"
    assert {final["equipo_id"], final["ficha"]["equipo_id"], final["ticket"]["equipo_id"]} == {"RACK-01"}
    assert (final["ticket"]["incidente_id"], final["ticket"]["lectura_id"]) == ("INC-001", "LEC-001")
    repetido = api.post(f"{BASE}/ticket").json()
    assert repetido["ticket"]["ticket_id"] == "TCK-001"


def test_rechazo_impide_el_ticket(api):
    enviar(api, 31.2)
    api.post(f"{BASE}/ficha", json=FICHA)
    api.post(f"{BASE}/propuesta", json=PROPUESTA)
    assert decidir(api, "rechazar").json()["estado"] == "RECHAZADO"
    assert api.post(f"{BASE}/ticket").status_code == 409


def test_nunca_se_usa_la_ficha_de_otro_equipo(api):
    enviar(api, 31.2, equipo="RACK-99")
    assert api.post(f"{BASE}/ficha", json=FICHA).status_code == 409
    assert api.get(BASE).json()["ficha"] is None


def test_p03_excepcion_deriva_a_revision(api):
    enviar(api, 31.2, equipo="RACK-99")
    r = api.post("/api/excepciones", json={"incidente_id": "INC-001", "equipo_id": "RACK-99",
                                           "origen": "rpa", "motivo": "Equipo inexistente"})
    assert r.json()["estado"] == "EN_REVISION"
    assert api.post(f"{BASE}/ticket").status_code == 409
    assert api.get("/api/eventos").json()[-1]["tipo"] == "EXCEPCION"


@pytest.mark.parametrize("cambio", [
    {"equipo_id": "RACK-02"}, {"temperatura_c": 39.0}, {"cola_atención": "Soporte de redes"},
    {"campo_extra": "x"}, {"resumen": " "}])
def test_json_de_ia_incorrecto_se_rechaza(api, cambio):
    enviar(api, 31.2)
    api.post(f"{BASE}/ficha", json=FICHA)
    assert api.post(f"{BASE}/propuesta", json=PROPUESTA | cambio).status_code == 422
    assert api.get(BASE).json()["estado"] == "CON_FICHA"


def test_excepcion_de_incidente_desconocido_queda_registrada(api):
    r = api.post("/api/excepciones", json={"incidente_id": "INC-999", "origen": "agente",
                                           "motivo": "El incidente no existe"})
    assert r.status_code == 201 and r.json()["estado"] is None
    assert api.get("/api/eventos").json()[-1]["incidente_id"] == "INC-999"


def test_catalogo_solo_acepta_id_exacto_y_escapa_html(api):
    assert "LAB-02" in api.get("/catalogo", params={"equipo": "RACK-01"}).text
    assert 'id="sin-resultado"' in api.get("/catalogo", params={"equipo": "RACK-0"}).text
    assert "<script>x" not in api.get("/catalogo", params={"equipo": "<script>x"}).text
