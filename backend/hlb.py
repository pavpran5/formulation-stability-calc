# Griffin Method
# HLB = 20 * Mh/MMh
# Mh = hydrophilic portion of molecule 
# M = molecular mass of whole molecule

def griffin_method(hydrophilic_mass , tot_molecular_mass):
    if hydrophilic_mass == 0 or tot_molecular_mass == 0:
        raise ValueError("Mass input must be greater than 0")
    HLB = 20 * (hydrophilic_mass / tot_molecular_mass)
    return HLB

# Davies Method
# HLB = 7 + Σ(hydrophilic group numbers) − Σ(lipophilic group numbers)
# group numbers refer to func group
def davies_method(hydrophilic_num , lipophilic_num):
    HLB = 7 + sum(hydrophilic_num) - sum(lipophilic_num)
    return HLB

print(davies_method([50] , [20]))
    



