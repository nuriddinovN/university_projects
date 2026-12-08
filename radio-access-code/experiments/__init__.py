"""The three controlled experiments."""
from experiments import carrier_separation, neighbour_strength, noise_level

ALL_EXPERIMENTS = {
    experiment.key: experiment
    for experiment in (carrier_separation.EXPERIMENT, noise_level.EXPERIMENT,
                       neighbour_strength.EXPERIMENT)
}
