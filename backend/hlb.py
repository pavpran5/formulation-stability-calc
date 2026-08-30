# Griffin method
# HLB = 20 * Mh/MMh
# Mh = hydrophilic portion of molecule 
# M = molecular mass of whole molecule

def griffin_method(hydrophilic_mass , tot_molecular_mass):
    if hydrophilic_mass == 0 or tot_molecular_mass == 0:
        raise ValueError("Mass input must be greater than 0")
    HLB = 20 * (hydrophilic_mass / tot_molecular_mass)
    return HLB



print(griffin_method(200 , 100))



