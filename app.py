from flask import Flask, jsonify, render_template, request
import math
import random
import time
import threading

app = Flask(__name__)
N = 8
SOLVER_LOCK = threading.Lock()


def lire_iterations(data):
    try:
        valeur = int(data.get("iterations", 100000))
    except (TypeError, ValueError):
        valeur = 100000
    return min(max(valeur, 1000), 300000)


def lire_reines(data):
    try:
        valeur = int(data.get("queens", 8))
    except (TypeError, ValueError):
        valeur = 8
    return min(max(valeur, 4), 14)


def conflits(solution):
    return sum(
        abs(solution[i] - solution[j]) == abs(i - j)
        for i in range(N) for j in range(i + 1, N)
    )


def conflit_pair(solution, i, j):
    return abs(solution[i] - solution[j]) == abs(i - j)


def variation_conflits(solution, voisin, i, j):
    """Calcule le changement de coût sans rescanner toutes les paires.

    Seules les paires contenant i ou j peuvent changer après l'échange.
    Le coût d'un voisin passe ainsi de O(N²) à O(N).
    """
    avant = apres = 0
    for k in range(N):
        if k == i or k == j:
            continue
        avant += conflit_pair(solution, i, k) + conflit_pair(solution, j, k)
        apres += conflit_pair(voisin, i, k) + conflit_pair(voisin, j, k)
    avant += conflit_pair(solution, i, j)
    apres += conflit_pair(voisin, i, j)
    return apres - avant


def resoudre_recuit(iterations=100000, seed=None):
    rng = random.Random(seed)
    solution = list(range(N))
    rng.shuffle(solution)
    cout = conflits(solution)
    meilleure, meilleur_cout = solution[:], cout
    temperature = 10.0
    steps = [{"board": solution[:], "conflicts": cout, "temperature": temperature}]
    # Le navigateur n'a pas besoin de recevoir des milliers d'images.
    intervalle_animation = max(1, iterations // 400)

    for iteration in range(iterations):
        if meilleur_cout == 0:
            break
        voisin = solution[:]
        i, j = rng.sample(range(N), 2)
        voisin[i], voisin[j] = voisin[j], voisin[i]
        delta = variation_conflits(solution, voisin, i, j)
        nouveau_cout = cout + delta
        if delta <= 0 or rng.random() < math.exp(-delta / temperature):
            solution, cout = voisin, nouveau_cout
            if cout < meilleur_cout:
                meilleure, meilleur_cout = solution[:], cout
        temperature = max(temperature * 0.995, 1e-6)

        # Limite le volume envoyé au navigateur tout en gardant une animation fluide.
        if iteration % intervalle_animation == 0 or meilleur_cout == 0:
            steps.append({"board": solution[:], "conflicts": cout,
                          "temperature": round(temperature, 4)})

    return {"board": meilleure, "conflicts": meilleur_cout,
            "iterations": iteration + 1, "steps": steps,
            "algorithm": "recuit"}


def resoudre_recherche_locale(iterations=100000, seed=None):
    rng = random.Random(seed)
    solution = list(range(N)); rng.shuffle(solution)
    cout = conflits(solution); steps = [{"board": solution[:], "conflicts": cout}]
    intervalle = max(1, iterations // 400)
    for iteration in range(iterations):
        if cout == 0: break
        meilleur = (cout, solution)
        for i in range(N):
            for j in range(i + 1, N):
                voisin = solution[:]; voisin[i], voisin[j] = voisin[j], voisin[i]
                score = conflits(voisin)
                if score < meilleur[0]: meilleur = (score, voisin)
        if meilleur[0] >= cout: break
        cout, solution = meilleur
        if iteration % intervalle == 0 or cout == 0:
            steps.append({"board": solution[:], "conflicts": cout})
    return {"board": solution, "conflicts": cout, "iterations": iteration + 1,
            "steps": steps, "algorithm": "locale"}


def resoudre_genetique(iterations=100000, seed=None):
    rng = random.Random(seed); taille = 40
    population = [rng.sample(range(N), N) for _ in range(taille)]
    meilleure = min(population, key=conflits); meilleur_cout = conflits(meilleure)
    steps = [{"board": meilleure[:], "conflicts": meilleur_cout}]
    generations = max(1, min(iterations, 2000) // 20)
    for generation in range(generations):
        scores = sorted((conflits(x), x) for x in population)
        if scores[0][0] < meilleur_cout: meilleure, meilleur_cout = scores[0][1][:], scores[0][0]
        if meilleur_cout == 0: break
        parents = [x for _, x in scores[:10]]; nouvelle = parents[:2]
        while len(nouvelle) < taille:
            a, b = rng.sample(parents, 2); debut, fin = sorted(rng.sample(range(N), 2))
            enfant = [None] * N; enfant[debut:fin] = a[debut:fin]
            reste = [v for v in b if v not in enfant]
            enfant = [v if v is not None else reste.pop(0) for v in enfant]
            if rng.random() < .18:
                i, j = rng.sample(range(N), 2); enfant[i], enfant[j] = enfant[j], enfant[i]
            nouvelle.append(enfant)
        population = nouvelle
        steps.append({"board": meilleure[:], "conflicts": meilleur_cout})
    return {"board": meilleure, "conflicts": meilleur_cout,
            "iterations": (generation + 1) * 20, "steps": steps,
            "algorithm": "genetique"}


def resoudre_tabou(iterations=100000, seed=None):
    rng = random.Random(seed); solution = list(range(N)); rng.shuffle(solution)
    cout = conflits(solution); meilleure, meilleur_cout = solution[:], cout
    tabou = {}; tenure = 12; limite = min(iterations, 10000)
    steps = [{"board": solution[:], "conflicts": cout}]
    intervalle = max(1, limite // 400)
    for iteration in range(limite):
        if meilleur_cout == 0: break
        candidats = []
        for i in range(N):
            for j in range(i + 1, N):
                voisin = solution[:]; voisin[i], voisin[j] = voisin[j], voisin[i]
                score = conflits(voisin); mouvement = tuple(sorted((solution[i], solution[j])))
                if tabou.get(mouvement, 0) <= iteration or score < meilleur_cout:
                    candidats.append((score, rng.random(), voisin, mouvement))
        if not candidats: break
        cout, _, solution, mouvement = min(candidats, key=lambda x: (x[0], x[1]))
        tabou[mouvement] = iteration + tenure
        if cout < meilleur_cout: meilleure, meilleur_cout = solution[:], cout
        if iteration % intervalle == 0 or meilleur_cout == 0:
            steps.append({"board": meilleure[:], "conflicts": meilleur_cout})
    return {"board": meilleure, "conflicts": meilleur_cout, "iterations": iteration + 1, "steps": steps, "algorithm": "tabou"}


ALGORITHMES = {
    "recuit": (resoudre_recuit, "Recuit simulé", "Explore avec souplesse : il accepte parfois un détour pour sortir d’un blocage."),
    "genetique": (resoudre_genetique, "Algorithme génétique", "Fait évoluer une population : sélection, croisement et mutation produisent de nouvelles solutions."),
    "locale": (resoudre_recherche_locale, "Recherche locale", "Améliore toujours la position actuelle, jusqu’à ce qu’aucun voisin ne soit meilleur."),
    "tabou": (resoudre_tabou, "Recherche tabou", "Garde une mémoire des mouvements récents pour éviter de revenir en arrière et sortir des cycles."),
}


def executer(nom, iterations, seed, queens=8):
    global N
    debut = time.perf_counter()
    resultat = None
    tentatives = 0
    # Les métaheuristiques sont stochastiques : on redémarre proprement si
    # une exploration reste dans un minimum local, sans changer l'objectif.
    with SOLVER_LOCK:
        N = queens
        for tentative in range(100):
            graine = None if seed is None else int(seed) + tentative
            resultat = ALGORITHMES[nom][0](iterations, graine)
            tentatives = tentative + 1
            if resultat["conflicts"] == 0:
                break
    resultat["name"] = ALGORITHMES[nom][1]
    resultat["description"] = ALGORITHMES[nom][2]
    resultat["attempts"] = tentatives
    resultat["queens"] = queens
    resultat["duration_ms"] = round((time.perf_counter() - debut) * 1000, 2)
    return resultat


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/algorithms")
def algorithms():
    return jsonify([{"id": key, "name": value[1], "description": value[2]}
                    for key, value in ALGORITHMES.items()])


@app.post("/api/solve")
def solve():
    data = request.get_json(silent=True) or {}
    iterations = lire_iterations(data)
    algorithm = data.get("algorithm", "recuit")
    if algorithm not in ALGORITHMES:
        return jsonify({"error": "Algorithme inconnu"}), 400
    result = executer(algorithm, iterations, data.get("seed"), lire_reines(data))
    return jsonify(result)


@app.post("/api/compare")
def compare():
    data = request.get_json(silent=True) or {}
    iterations = lire_iterations(data)
    noms = [x for x in data.get("algorithms", []) if x in ALGORITHMES]
    if not noms: return jsonify({"error": "Choisissez au moins un algorithme"}), 400
    queens = lire_reines(data)
    return jsonify({"results": [executer(nom, iterations, data.get("seed"), queens) for nom in noms]})


if __name__ == "__main__":
    app.run(debug=False)
