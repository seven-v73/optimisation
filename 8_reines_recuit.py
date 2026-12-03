"""Résolution du problème des 8 reines par recuit simulé.

Une solution est une permutation s : s[colonne] = ligne de la reine.
La permutation garantit qu'il n'y a jamais deux reines sur une même ligne.
"""

import math
import random

N = 8


def conflits(solution):
    """Retourne le nombre de paires de reines qui se menacent.

    Deux reines placées aux colonnes i et j sont en conflit si elles sont sur
    la même diagonale : abs(solution[i] - solution[j]) == abs(i - j).
    """
    total = 0
    for i in range(N):
        for j in range(i + 1, N):
            if abs(solution[i] - solution[j]) == abs(i - j):
                total += 1
    return total


def recuit_simule(iterations=100_000, temperature_initiale=10.0,
                  refroidissement=0.995):
    """Cherche une solution de coût nul par recuit simulé."""
    solution = list(range(N))
    random.shuffle(solution)
    cout = conflits(solution)
    meilleure = solution[:]
    meilleur_cout = cout
    temperature = temperature_initiale

    for _ in range(iterations):
        if meilleur_cout == 0:
            break

        # Voisinage : échanger les lignes de deux colonnes.
        i, j = random.sample(range(N), 2)
        voisin = solution[:]
        voisin[i], voisin[j] = voisin[j], voisin[i]
        nouveau_cout = conflits(voisin)
        delta = nouveau_cout - cout

        # Acceptation systématique si amélioration, sinon acceptation
        # probabiliste pour sortir des minima locaux.
        if delta <= 0 or random.random() < math.exp(-delta / temperature):
            solution, cout = voisin, nouveau_cout
            if cout < meilleur_cout:
                meilleure, meilleur_cout = solution[:], cout

        temperature *= refroidissement
        if temperature < 1e-6:
            temperature = 1e-6

    return meilleure, meilleur_cout


def afficher(solution):
    print("\nÉchiquier final :")
    for ligne in range(N):
        print(" ".join("Q" if solution[colonne] == ligne else "."
                      for colonne in range(N)))


def main():
    # Une graine rend l'exécution reproductible. La boucle garantit une
    # solution complète même si un essai isolé s'arrête dans un minimum local.
    random.seed(42)
    for essai in range(1, 101):
        solution, cout = recuit_simule()
        if cout == 0:
            break

    afficher(solution)
    print(f"Configuration (colonne -> ligne) : {solution}")
    print(f"Nombre de conflits f(s) = {cout}")
    print(f"Nombre d'essais : {essai}")

    if cout != 0:
        raise RuntimeError("Aucune solution sans conflit n'a été trouvée.")


if __name__ == "__main__":
    main()
