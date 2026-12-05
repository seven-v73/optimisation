# Les 8 reines - laboratoire de métaheuristiques

Une expérience web interactive pour comprendre comment plusieurs métaheuristiques cherchent une configuration d’échiquier sans conflit.

## Outils et technologies utilisés

### Backend

- **Python 3** : langage principal de l’application ;
- **Flask** : serveur web léger et création des routes API ;
- **random** : génération des configurations et gestion des graines reproductibles ;
- **math** : calcul de la probabilité d’acceptation du recuit simulé ;
- **time** : mesure du temps d’exécution des algorithmes.

### Algorithmes

- **Recuit simulé** : exploration probabiliste avec température décroissante ;
- **Algorithme génétique** : sélection, croisement et mutation d’une population ;
- **Recherche locale** : amélioration progressive par échanges de reines ;
- **Recherche tabou** : recherche locale avec mémoire des mouvements récents.

Toutes les méthodes utilisent une représentation par permutation : l’index représente une colonne et la valeur représente la ligne de la reine.

### Frontend

- **HTML5** : structure sémantique de l’interface ;
- **CSS3** : mise en page responsive, palette, états visuels et accessibilité ;
- **JavaScript vanilla** : animation de l’échiquier, appels API et comparaison des résultats ;
- **Fetch API** : communication asynchrone entre l’interface et Flask ;
- **Google Fonts** : typographies DM Sans, DM Mono et Fraunces.

### API et validation

- **JSON** : format d’échange entre le navigateur et le serveur ;
- **API REST Flask** : résolution individuelle, comparaison et liste des algorithmes ;
- **pytest** et le **client de test Flask** : vérification des routes, des solutions et des entrées invalides (`tests/`).

## Ce que l’on peut explorer

- lancer une méthode et suivre ses configurations ;
- comparer le recuit simulé, l’algorithme génétique, la recherche locale et la recherche tabou ;
- rejouer une expérience avec une graine identique ;
- choisir une taille d’échiquier de 4 à 14 reines ;
- observer le nombre de conflits, le temps d’exécution et le nombre d’étapes ;
- vérifier l’objectif final : `f(s) = 0`.

## Lancer le projet

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

Ouvrir ensuite `http://127.0.0.1:5000`.

## Lancer les tests

```bash
pip install -r requirements-dev.txt
python3 -m pytest
```

## Pourquoi ce projet est intéressant

Le projet rend visible un sujet souvent abstrait : les méthodes ne suivent pas toutes le même chemin. Elles peuvent produire des configurations différentes, avec des vitesses et des comportements différents, tout en visant le même objectif mathématique.

## API

- `GET /api/algorithms` — liste les méthodes disponibles ;
- `POST /api/solve` — lance une méthode (`algorithm`, `iterations`, `seed`) ;
- `POST /api/compare` — compare plusieurs méthodes (`algorithms`, `iterations`, `seed`).

La taille peut être fournie avec le champ `queens`. Les résultats indiquent également le nombre de tentatives nécessaires lorsqu’une méthode rencontre un minimum local. Le champ `steps` contient au plus 400 configurations réparties sur toute la recherche, redémarrages compris (champ `attempt`).

Une requête invalide (corps qui n’est pas un objet JSON, graine non entière, algorithme inconnu) renvoie un code `400` avec un champ `error`.
