"""Advisory routing. The billing engine never reads a classifier score."""
import math
import re
from collections import Counter

CORPUS = {
    "Dock operations": [
        "detention billed extra hours wait dock",
        "driver waited past free time at receiving",
        "unloading delay gate queue waiting time",
        "half hour detention charged for late unloading",
    ],
    "Carrier rates": [
        "revised rate quoted by dispatch",
        "linehaul charge revised tariff rate",
        "original quote changed base price",
        "different linehaul contract amount",
    ],
    "Delivery records": [
        "signed receipt will follow",
        "delivery slip missing separate batch",
        "proof of delivery enclosed receipt",
        "send signed delivery paperwork",
    ],
}


def tokens(note):
    return re.findall(r"[a-z]{4,}", note.lower())


COUNTS = {label: Counter(tokens(" ".join(notes))) for label, notes in CORPUS.items()}
VOCAB = set().union(*COUNTS.values())


def suggest(note):
    """Multinomial naive Bayes, equal priors and Laplace smoothing."""
    words = [word for word in tokens(note) if word in VOCAB]
    if len(set(words)) < 2:
        return "Unassigned"
    scores = {}
    for team, counts in COUNTS.items():
        denominator = sum(counts.values()) + len(VOCAB)
        scores[team] = sum(math.log((counts[w] + 1) / denominator) for w in words)
    best, second = sorted(scores, key=scores.get, reverse=True)[:2]
    return best if scores[best] - scores[second] >= math.log(2) else "Unassigned"
