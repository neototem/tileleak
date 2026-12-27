"""How repeated observations make random labels predictable with 1-NN."""
from random import Random


def experiment(seed=42, n=1000):
    """Each site has one intensity and a random label. Revisit 75% of sites."""
    rng = Random(seed)
    sites = [(rng.random(), rng.randrange(2)) for _ in range(2*n)]
    training = sites[:n]
    unseen = sites[n:]
    repeated = 3*n//4

    def accuracy(samples):
        correct = 0
        for value, label in samples:
            nearest = min(training, key=lambda row: abs(row[0]-value))
            correct += nearest[1] == label
        return correct / len(samples)

    return accuracy(training[:repeated] + unseen[repeated:]), accuracy(unseen)


if __name__ == "__main__":
    mixed, disjoint = experiment()
    print(f"75% repeated sites: {mixed:.1%}")
    print(f"All new sites:     {disjoint:.1%}")
