import runpy
from pathlib import Path

import pytest

import app as module


@pytest.fixture
def client():
    return module.app.test_client()


def sans_conflit(board, n):
    return sorted(board) == list(range(n)) and all(
        abs(board[i] - board[j]) != abs(i - j)
        for i in range(n) for j in range(i + 1, n)
    )


def test_page_accueil(client):
    assert client.get("/").status_code == 200


def test_liste_des_algorithmes(client):
    ids = [a["id"] for a in client.get("/api/algorithms").get_json()]
    assert ids == ["recuit", "genetique", "locale", "tabou"]


@pytest.mark.parametrize("algorithm", list(module.ALGORITHMES))
@pytest.mark.parametrize("queens", [4, 8, 14])
def test_solution_valide(client, algorithm, queens):
    r = client.post("/api/solve", json={"algorithm": algorithm, "queens": queens, "seed": 3})
    assert r.status_code == 200
    data = r.get_json()
    assert data["conflicts"] == 0
    assert sans_conflit(data["board"], queens)
    # L'animation est bornée et se termine sur la solution renvoyée.
    assert 1 <= len(data["steps"]) <= module.MAX_IMAGES
    assert data["steps"][-1]["board"] == data["board"]
    assert data["steps"][-1]["attempt"] == data["attempts"]


def test_animation_recuit_non_vide(client):
    # Régression : l'intervalle dépendait du budget, d'où 2 à 4 images seulement.
    data = client.post("/api/solve", json={"algorithm": "recuit", "seed": 1}).get_json()
    assert len(data["steps"]) > 50


def test_meme_graine_meme_resultat(client):
    corps = {"algorithm": "recuit", "seed": 7, "queens": 10}
    a = client.post("/api/solve", json=corps).get_json()
    b = client.post("/api/solve", json=corps).get_json()
    assert a["board"] == b["board"] and a["steps"] == b["steps"]


def test_comparaison(client):
    r = client.post("/api/compare", json={"algorithms": list(module.ALGORITHMES), "seed": 1})
    assert r.status_code == 200
    assert [x["algorithm"] for x in r.get_json()["results"]] == list(module.ALGORITHMES)


@pytest.mark.parametrize("url, corps", [
    ("/api/solve", {"algorithm": "inconnu"}),
    ("/api/solve", {"algorithm": ["recuit"]}),
    ("/api/solve", {"seed": "abc"}),
    ("/api/solve", {"seed": True}),
    ("/api/solve", [1, 2]),
    ("/api/compare", {"algorithms": 5}),
    ("/api/compare", {"algorithms": [["recuit"]]}),
    ("/api/compare", {"algorithms": []}),
    ("/api/compare", {"algorithms": ["recuit"], "seed": {}}),
])
def test_entrees_invalides(client, url, corps):
    r = client.post(url, json=corps)
    assert r.status_code == 400
    assert r.get_json()["error"]


def test_graine_infinie_refusee(client):
    r = client.post("/api/solve", data='{"seed": Infinity}', content_type="application/json")
    assert r.status_code == 400


def test_parametres_numeriques_bornes(client):
    r = client.post("/api/solve", data='{"iterations": Infinity, "queens": "x"}',
                    content_type="application/json")
    assert r.status_code == 200
    assert r.get_json()["queens"] == 8


def test_trace_bornee_et_complete():
    trace = module.Trace()
    for k in range(100_000):
        trace.ajouter([k], k)
    images = trace.resultat()
    assert len(images) <= 2 * module.MAX_IMAGES + 1
    assert images[0]["conflicts"] == 0
    assert images[-1]["conflicts"] == 99_999


def test_echantillonner_garde_extremites():
    images = list(range(1000))
    reduit = module.echantillonner(images, 400)
    assert len(reduit) == 400 and reduit[0] == 0 and reduit[-1] == 999


def test_script_autonome(capsys):
    script = Path(__file__).resolve().parent.parent / "8_reines_recuit.py"
    runpy.run_path(str(script), run_name="__main__")
    assert "f(s) = 0" in capsys.readouterr().out
