from flask import Flask, jsonify, render_template, request
import math
import random
import time
import threading

app = Flask(__name__)
N = 8
SOLVER_LOCK = threading.Lock()
# Nombre maximal d'images envoyées au navigateur pour une animation.
MAX_IMAGES = 400


class RequeteInvalide(Exception):
    """Erreur de saisie renvoyée au client avec un code 400."""


@app.errorhandler(RequeteInvalide)
def requete_invalide(erreur):
    return jsonify({"error": str(erreur)}), 400


def lire_json():
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise RequeteInvalide("Le corps de la requête doit être un objet JSON.")
    return data


def lire_entier(data, cle, defaut, minimum, maximum):
    try:
        valeur = int(data.get(cle, defaut))
    except (TypeError, ValueError, OverflowError):
        valeur = defaut
    return min(max(valeur, minimum), maximum)


def lire_iterations(data):
    return lire_entier(data, "iterations", 100000, 1000, 300000)


def lire_reines(data):
    return lire_entier(data, "queens", 8, 4, 14)


def lire_graine(data):
    valeur = data.get("seed")
    if valeur is None or valeur == "":
        return None
    if isinstance(valeur, bool):
        raise RequeteInvalide("La graine doit être un nombre entier.")
    try:
        return int(valeur)
    except (TypeError, ValueError, OverflowError):
        raise RequeteInvalide("La graine doit être un nombre entier.") from None


class Trace:
    """Enregistre les configurations visitées pour l'animation.

    Le pas d'échantillonnage double dès que la trace dépasse 2 × MAX_IMAGES :
    la mémoire reste bornée et les images couvrent toute la recherche, qu'elle
    dure 50 ou 300 000 itérations. La dernière configuration est toujours gardée.
    """

    def __init__(self):
        self.images = []
        self.pas = 1
        self.vues = 0
        self.derniere = None

    def ajouter(self, board, conflicts, **extra):
        self.derniere = (board, conflicts, extra)
        if self.vues % self.pas == 0:
            self.images.append(self._image(*self.derniere))
            if len(self.images) > 2 * MAX_IMAGES:
                self.images = self.images[::2]
                self.pas *= 2
        self.vues += 1

    def resultat(self):
        images = list(self.images)
        # La dernière image est conservée si son rang est un multiple du pas.
        if self.derniere is not None and (self.vues - 1) % self.pas != 0:
            images.append(self._image(*self.derniere))
        return images

    @staticmethod
    def _image(board, conflicts, extra):
        return {"board": board[:], "conflicts": conflicts, **extra}


def echantillonner(images, maximum=MAX_IMAGES):
    """Réduit une liste d'images à `maximum` éléments répartis uniformément."""
    if len(images) <= maximum:
        return images
    dernier = len(images) - 1
    return [images[round(k * dernier / (maximum - 1))] for k in range(maximum)]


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
    trace = Trace()
    trace.ajouter(solution, cout, temperature=temperature)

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
            # On n'anime que les mouvements acceptés : chaque image change.
            trace.ajouter(solution, cout, temperature=round(temperature, 4))
        temperature = max(temperature * 0.995, 1e-6)

    return {"board": meilleure, "conflicts": meilleur_cout,
            "iterations": iteration + 1, "steps": trace.resultat(),
            "algorithm": "recuit"}


def resoudre_recherche_locale(iterations=100000, seed=None):
    rng = random.Random(seed)
    solution = list(range(N)); rng.shuffle(solution)
    cout = conflits(solution)
    trace = Trace(); trace.ajouter(solution, cout)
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
        trace.ajouter(solution, cout)
    return {"board": solution, "conflicts": cout, "iterations": iteration + 1,
            "steps": trace.resultat(), "algorithm": "locale"}


def resoudre_genetique(iterations=100000, seed=None):
    rng = random.Random(seed); taille = 40
    population = [rng.sample(range(N), N) for _ in range(taille)]
    meilleure = min(population, key=conflits); meilleur_cout = conflits(meilleure)
    trace = Trace(); trace.ajouter(meilleure, meilleur_cout)
    generations = max(1, min(iterations, 2000) // 20)
    for generation in range(generations):
        scores = sorted((conflits(x), x) for x in population)
        if scores[0][0] < meilleur_cout: meilleure, meilleur_cout = scores[0][1][:], scores[0][0]
        # Génération 0 déjà enregistrée ; on trace avant l'arrêt pour garder la solution.
        if generation: trace.ajouter(meilleure, meilleur_cout)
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
    return {"board": meilleure, "conflicts": meilleur_cout,
            "iterations": (generation + 1) * 20, "steps": trace.resultat(),
            "algorithm": "genetique"}


def resoudre_tabou(iterations=100000, seed=None):
    rng = random.Random(seed); solution = list(range(N)); rng.shuffle(solution)
    cout = conflits(solution); meilleure, meilleur_cout = solution[:], cout
    tabou = {}; tenure = 12; limite = min(iterations, 10000)
    trace = Trace(); trace.ajouter(solution, cout)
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
        # La position courante montre les détours autorisés par la mémoire tabou.
        trace.ajouter(solution, cout)
    return {"board": meilleure, "conflicts": meilleur_cout, "iterations": iteration + 1,
            "steps": trace.resultat(), "algorithm": "tabou"}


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
    images = []
    # Les métaheuristiques sont stochastiques : on redémarre proprement si
    # une exploration reste dans un minimum local, sans changer l'objectif.
    with SOLVER_LOCK:
        N = queens
        for tentative in range(100):
            graine = None if seed is None else seed + tentative
            resultat = ALGORITHMES[nom][0](iterations, graine)
            tentatives = tentative + 1
            # L'animation montre aussi les redémarrages.
            images.extend({**image, "attempt": tentatives} for image in resultat["steps"])
            if resultat["conflicts"] == 0:
                break
    resultat["steps"] = echantillonner(images)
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
    data = lire_json()
    algorithm = data.get("algorithm", "recuit")
    if not isinstance(algorithm, str) or algorithm not in ALGORITHMES:
        raise RequeteInvalide("Algorithme inconnu.")
    result = executer(algorithm, lire_iterations(data), lire_graine(data), lire_reines(data))
    return jsonify(result)


@app.post("/api/compare")
def compare():
    data = lire_json()
    demandes = data.get("algorithms", [])
    if not isinstance(demandes, list):
        raise RequeteInvalide("Le champ algorithms doit être une liste.")
    noms = [x for x in demandes if isinstance(x, str) and x in ALGORITHMES]
    if not noms:
        raise RequeteInvalide("Choisissez au moins un algorithme.")
    iterations, graine, queens = lire_iterations(data), lire_graine(data), lire_reines(data)
    return jsonify({"results": [executer(nom, iterations, graine, queens) for nom in noms]})


if __name__ == "__main__":
    app.run(debug=False)
