from pydefect.database.database import oxidation_state
from pydefect.input_maker.defect import SimpleDefect
from pydefect.input_maker.defect_entries_maker import copy_to_structure, to_istructure, add_atom_to_structure
from pydefect.input_maker.defect_set_maker import DefectSetMaker, charge_set
from pydefect.input_maker.supercell_info import SupercellInfo
from pymatgen.core import Structure, IStructure
from scipy.spatial import KDTree
from vise.util.structure_symmetrizer import StructureSymmetrizer
import itertools
import json
import numpy as np
from tqdm import tqdm
import os
import re
import yaml

def get_element_from_name(name):
    # match abc drop 123
    return re.match(r"^([A-Z]?[a-z]?)", name).groups()[0]

class ComplexDefect:
    """由两个简单点缺陷组成的复合缺陷基类"""
    def __init__(self, defect_pair: (SimpleDefect, SimpleDefect)):
        defect_pair = sorted(defect_pair, key=lambda x: x.out_atom, reverse=True)
        self.defect1, self.defect2 = defect_pair
        self.name = f"{self.defect1.name}+{self.defect2.name}"
        self.in_atoms = [self.defect1.in_atom, self.defect2.in_atom]
        self.out_atoms = [self.defect1.out_atom, self.defect2.out_atom]
        # in can be element or None as vacancy
        self.in_elements = self.in_atoms
        # out can be element or i as interstitial
        # out has number
        self.out_elements = list(map(get_element_from_name, self.out_atoms))

        self.charges = self.charge_list()

    def charge_list(self):
        """返回所有可能的电荷组合"""
        
        charge_diff = sum(map(oxidation_state, self.in_elements)) - sum(map(oxidation_state, self.out_elements))
        return charge_set(charge_diff) if charge_diff !=0 else [-1, 0, 1]

def create_defect_structures(supercell_info: SupercellInfo, defect: SimpleDefect) -> (IStructure, np.ndarray):
    """
    for single defect
    Create defect structures for VASP.
    Args:
        supercell_info: SupercellInfo object.
        defect: SimpleDefect object.
    Returns:
        defect_structure: IStructure object.
    """
    
    structure = copy_to_structure(supercell_info.structure)

    if defect.out_atom[0] == "i":
        index = int(defect.out_atom[1:]) - 1
        site = supercell_info.interstitials[index]
        coords = supercell_info.interstitials[index].frac_coords
    else:
        site = supercell_info.sites[defect.out_atom]
        index = site.equivalent_atoms[0]
        coords = structure.pop(index).frac_coords

    if defect.in_atom:
        add_atom_to_structure(structure, defect.in_atom, coords)
    
    # print(f"{defect.out_atom} --> {defect.in_atom}: {coords}")
    
    return to_istructure(structure), coords

def create_defect_structures_sym(symmetrizer: StructureSymmetrizer, defect_in_atom: str, defect_out_atom:str) -> (IStructure, np.ndarray):
    """
    for the second defect
    no interstitials
    Create defect structures for VASP.
    Args:
        supercell_info: SupercellInfo object.
        defect: SimpleDefect object.
    Returns:
        defect_structure: IStructure object.
    """
    
    structure = copy_to_structure(symmetrizer.structure)
    site = symmetrizer.sites[defect_out_atom]
    index = site.equivalent_atoms[0]
    coords = structure.pop(index).frac_coords

    if defect_in_atom:
        add_atom_to_structure(structure, defect_in_atom, coords)
    
    # print(f"{defect_out_atom} --> {defect_in_atom}: {coords}")
    
    return to_istructure(structure), coords

def generate_complex_defects_strcutre(supercell_info, dopants, pair_distance_threshold, pairs):
    supercell = supercell_info.structure
    no_defect_sym = StructureSymmetrizer(supercell)
    tree_supercell = KDTree(supercell.frac_coords)
    # single_defect_set = DefectSetMaker(supercell_info, dopants=dopants)
    # pairs = list(itertools.combinations_with_replacement(single_defect_set.defect_set, 2))
    # pairs = list(itertools.combinations_with_replacement(single_defect_list, 2))

    complex_defect_set = {}
    for p in pairs:
        complex_defect = ComplexDefect(p)
        if complex_defect.defect1.name not in complex_defect_set:
            complex_defect_set[complex_defect.defect1.name] = []
        
        # if complex_defect.defect1.out_atom[0] == "i" and complex_defect.defect2.out_atom[0] == "i":
        if complex_defect.defect2.out_atom[0] == "i":
            continue
        if complex_defect.defect1.out_atom[0] == "i" and complex_defect.out_elements[1] == complex_defect.in_elements[0]:
            continue
        if complex_defect.defect1.in_atom in dopants and complex_defect.defect2.in_atom in dopants and complex_defect.defect1.in_atom != complex_defect.defect2.in_atom:
            continue

        complex_defect_set[complex_defect.defect1.name].append(complex_defect)


    complex_defect_entries = []

    for defect1_name in tqdm(complex_defect_set):
        for complex_defect in complex_defect_set[defect1_name]:
            single_defect_structure, single_defect_coords = create_defect_structures(supercell_info, complex_defect.defect1)
            break

        sym_with_defect = StructureSymmetrizer(single_defect_structure)

        for complex_defect in complex_defect_set[defect1_name]:
            for site in sym_with_defect.sites:
                # element match
                if get_element_from_name(site) != complex_defect.out_elements[1]:
                    continue
                
                # escape defect1
                _coords = single_defect_structure[sym_with_defect.sites[site].equivalent_atoms[0]].frac_coords
                if np.allclose(_coords, single_defect_coords):
                    continue
                
                # site match
                # get origin site
                distance, index = tree_supercell.query(_coords)
                if distance > 1e-2:
                    #print(site, distance)
                    continue

                for _site in no_defect_sym.sites:
                    if index in no_defect_sym.sites[_site].equivalent_atoms:
                        break
                else:
                    #print("not a site")
                    _site = "not a site"
                
                if _site != complex_defect.defect2.out_atom:
                    continue

                complex_defect_structure, complex_defect_coords = create_defect_structures_sym(sym_with_defect, complex_defect.defect2.in_atom, site)
                coords_diff = (single_defect_coords - complex_defect_coords)
                coords_diff -= np.round(coords_diff)
                _distance = np.linalg.norm(coords_diff.dot(supercell.lattice.matrix))

                if _distance < pair_distance_threshold:
                    print(complex_defect.name, site, _distance)
                    complex_defect_entries.append([complex_defect, site, _distance, complex_defect_structure])
            print()
    
    return complex_defect_entries


# defect_path = "/mnt/shared/home/2sidesniddle/spin_defect/LaN/defect"
# supercell_info = SupercellInfo.from_dict(json.load(open(f"{defect_path}/supercell_info.json")))
# dopants=[]
# pair_distance_threshold = 3
# complex_defect_entries = generate_complex_defects_strcutre(supercell_info, dopants, pair_distance_threshold)
# dump_complex_defect_structure(complex_defect_entries)