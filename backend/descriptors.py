from rdkit import Chem
from rdkit.Chem import Descriptors, GetPeriodicTable

pt = GetPeriodicTable()


# total molecular weight of the molecule
def molW(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    weight = Descriptors.MolWt(mol)
    return weight


# molecular weight of the lipophilic tail (CH2/CH3 carbons, plus their hydrogens)
def lipoW(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    backbone_totalW = 0
    matches = mol.GetSubstructMatches(Chem.MolFromSmarts("[CH2,CH3;!$([CH2,CH3][OX2;$([OX2]([#6])[#6])])]"))
    for group in matches:
        for index in group:
            atom = mol.GetAtomWithIdx(index)
            atom_mass = atom.GetMass()
            h_mass = atom.GetTotalNumHs() * pt.GetAtomicWeight(1)
            backbone_totalW += atom_mass + h_mass
    return backbone_totalW


# mass of some of a molecule's atoms, with their hydrogens
def atoms_mass(mol, indexes):
    total = 0
    for index in indexes:
        atom = mol.GetAtomWithIdx(index)
        total += atom.GetMass() + atom.GetTotalNumHs() * pt.GetAtomicWeight(1)
    return total


# the atoms of a plain hydrocarbon chain that starts at `start` (without going back through
# `came_from`): carbon only and no ring atoms; branches and double bonds are fine.
# Returns None if it is not a plain chain.
def plain_chain(mol, start, came_from):
    chain = {start}
    stack = [start]
    while stack:
        atom = mol.GetAtomWithIdx(stack.pop())
        if atom.GetSymbol() != "C" or atom.IsInRing():
            return None
        for neighbor in atom.GetNeighbors():
            index = neighbor.GetIdx()
            if index != came_from and index not in chain:
                chain.add(index)
                stack.append(index)
    return chain


# R-C(=O)-O-C: R, the carbonyl carbon, its oxygen, the ester oxygen, the alcohol-side carbon
ESTER = Chem.MolFromSmarts("[#6][CX3](=O)[OX2][#6]")


FREE_HYDROXYL = Chem.MolFromSmarts("[OX2H1;!$([OX2H1][CX3]=[OX1])]")
OXYETHYLENE = Chem.MolFromSmarts("[OX2][CH2][CH2][OX2]")


# the alcohol side of an ester: everything reachable from the ester oxygen without
# crossing into any ester's carbonyl (so other esters' acid chains are not included)
def alcohol_side(mol, ester_o, ester_bonds):
    side = {ester_o}
    stack = [ester_o]
    while stack:
        index = stack.pop()
        for neighbor in mol.GetAtomWithIdx(index).GetNeighbors():
            j = neighbor.GetIdx()
            if j not in side and (index, j) not in ester_bonds:
                side.add(j)
                stack.append(j)
    return side


# a polyol or PEG: only C, H and O; no plain hydrocarbon chain of 8+ carbons (carbons with
# no oxygen attached, outside rings); and at least one free -OH or one oxyethylene unit
def is_polyol_or_peg(mol, side):
    if any(mol.GetAtomWithIdx(i).GetSymbol() not in ("C", "O", "H") for i in side):
        return False
    hydrocarbon = {
        i for i in side
        if mol.GetAtomWithIdx(i).GetSymbol() == "C" and not mol.GetAtomWithIdx(i).IsInRing()
        and all(n.GetSymbol() != "O" for n in mol.GetAtomWithIdx(i).GetNeighbors())
    }
    seen = set()
    for start in hydrocarbon:
        if start in seen:
            continue
        run = {start}
        stack = [start]
        while stack:
            for neighbor in mol.GetAtomWithIdx(stack.pop()).GetNeighbors():
                j = neighbor.GetIdx()
                if j in hydrocarbon and j not in run:
                    run.add(j)
                    stack.append(j)
        seen |= run
        if len(run) >= 8:
            return False
    has_oh = any(match[0] in side for match in mol.GetSubstructMatches(FREE_HYDROXYL))
    has_eo = any(all(i in side for i in match) for match in mol.GetSubstructMatches(OXYETHYLENE))
    return has_oh or has_eo


# Griffin's ester rule: the molecular weight of the free fatty acid R-C(=O)-OH behind each
# ester whose acid has 8 or more carbons (R is a plain hydrocarbon chain of 7 or more) and
# whose alcohol side is a polyol or PEG (so wax esters and oils keep the old method)
def fatty_acid_masses(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    matches = mol.GetSubstructMatches(ESTER)
    # the ester oxygen -> carbonyl bond of every ester, which the alcohol side never crosses
    ester_bonds = {(ester_o, carbonyl_c) for _, carbonyl_c, _, ester_o, _ in matches}
    masses = []
    for r_start, carbonyl_c, carbonyl_o, ester_o, _ in matches:
        chain = plain_chain(mol, r_start, carbonyl_c)
        if chain is None or len(chain) + 1 < 8:
            continue
        if is_polyol_or_peg(mol, alcohol_side(mol, ester_o, ester_bonds)):
            # the acid is R + C(=O) + the ester oxygen, which gains one hydrogen (-OH)
            masses.append(atoms_mass(mol, chain | {carbonyl_c, carbonyl_o, ester_o}) + pt.GetAtomicWeight(1))
    return masses


# the -OH end of an ethoxylate: HO-CH2-CH2-O- where the last O is a real ether (no H),
# so ethylene glycol HO-CH2-CH2-OH does not match
ETHOXYLATE_END = Chem.MolFromSmarts("[OX2H1][CH2][CH2][OX2H0]")


def is_chain_ch2(atom):
    return atom.GetSymbol() == "C" and atom.GetTotalNumHs() == 2 and not atom.IsInRing()


# Griffin's ethoxylate rule: the mass of the -O-CH2-CH2- units in each R-(O-CH2-CH2)n-OH
# whose R is a plain hydrocarbon chain of 8 or more carbons. The terminal OH is not counted.
def oxyethylene_mass(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    total = 0
    for _, c1, c2, oxygen in mol.GetSubstructMatches(ETHOXYLATE_END):
        units = [c1, c2, oxygen]
        previous = c2
        while True:
            # the atom on the far side of this ether oxygen
            far = [a for a in mol.GetAtomWithIdx(oxygen).GetNeighbors() if a.GetIdx() != previous][0]
            # is it another -CH2-CH2-O- unit?
            step = [a for a in far.GetNeighbors() if a.GetIdx() != oxygen]
            if is_chain_ch2(far) and len(step) == 1 and is_chain_ch2(step[0]):
                after = [a for a in step[0].GetNeighbors() if a.GetIdx() != far.GetIdx()]
                if len(after) == 1 and after[0].GetSymbol() == "O" and after[0].GetDegree() == 2:
                    units += [far.GetIdx(), step[0].GetIdx(), after[0].GetIdx()]
                    previous = step[0].GetIdx()
                    oxygen = after[0].GetIdx()
                    continue
            # no more units: the rest must be the fatty chain R
            chain = plain_chain(mol, far.GetIdx(), oxygen)
            if chain is not None and len(chain) >= 8:
                total += atoms_mass(mol, units)
            break
    return total

         
   