# import math module for exponent function
from math import exp

# calculate hlb gap with oil phase and surfactant hlb scores

def hlb_gap(oil_hlb, surfactant_hlb):
    gap = abs(oil_hlb - surfactant_hlb)
    return gap

# plug in hlb gap into interfacial free-energy mismatch parameter of totat stability equation
# alpha/beta are fit, not from the figma
# figma provides formula shape + a discrete gap->score table, no real parameter values 
# fit via least-squares (scipy curve_fit) against each range's midpoint (e.g. gap=1.5, score=0.87).
# PLACEHOLDER - needs recalibration against real formulation data later.

def score(oil_hlb, surfactant_hlb, alpha=0.0604, beta=2.098):
    gap = hlb_gap(oil_hlb, surfactant_hlb)
    return exp(-alpha * gap**beta)
