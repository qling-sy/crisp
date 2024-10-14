#!/usr/bin/env python3

import copy
import json
import os
import numpy as np
import argparse
import pandas as pd

pd.set_option("display.max_rows", None)


class Poscar:
    def __init__(self, poscarPath):
        """
        read the POSCAR file

        Ca4 O4                   # comment
        1.0                      # scaling
        9.678532 0.0 0.0         # lattice vector 1
        0.0 9.678532 0.0         # lattice vector 2
        0.0 0.0 9.678532         # lattice vector 3
        Ca                       # element list
        1                        # element number list
        Direct# or Cartesian     # coordinate type
        0.5 0.5 0.5              # coordinate list
        ...

        """
        # read POSCAR file
        with open(poscarPath, "r") as poscar:
            # read comment and scaling
            self.comment = poscar.readline().strip()
            scaling = float(poscar.readline().strip())

            # read lattice
            lattice = []
            for _ in range(3):
                lattice.append(poscar.readline().split())
            lattice = np.array(lattice)
            self.lattice = lattice.reshape(3, 3).astype(float) * scaling
            self.reciprocal = np.linalg.inv(self.lattice)

            # read element and number
            self.element = [
                element.replace("/", "") for element in poscar.readline().split()
            ]
            self.number = list(np.array(poscar.readline().split()).astype(int))

            # read selective dynamics and type = Direct or Cartesian
            coordinate = poscar.readline().strip()[0].upper()
            self.isDirect = coordinate == "D"

            # read atomic position and additional information
            position = []
            addition = []

            while True:
                line = poscar.readline().split()
                if line:
                    position.append(line[:3])
                    addition.append(" ".join(line[3:]))
                else:
                    break

        self.position = np.array(position).astype(float)
        self.addition = addition

        # label for every atom (element of the atom, index of the atom in the element list)
        element_array = np.repeat(self.element, self.number)
        index_array = sum([list(range(_number)) for _number in self.number], [])
        all_index = list(range(sum(self.number)))
        self.label = list(zip(element_array, index_array, all_index))

        self.addition = self.label

    def write(self, poscarPath):
        poscar_string = self.comment + "\n1.\n"
        for lattice_str in self.lattice.astype("str"):
            poscar_string += " ".join(lattice_str) + "\n"
        poscar_string += " ".join(self.element) + "\n"
        poscar_string += " ".join(np.array(self.number).astype("str")) + "\n"
        poscar_string += ("D" if self.isDirect else "C") + "\n"

        for atom_str, addition in zip(self.position.astype("str"), self.addition):
            poscar_string += " ".join(atom_str) + " " + str(addition) + "\n"
        poscar_string += "\n"

        with open(poscarPath, "w") as f:
            f.write(poscar_string)

    def copy(self):
        # make a copy
        return copy.deepcopy(self)

    def d2c(self):
        # covert Direct coordinate to Cartesian coordinate
        if self.isDirect:
            self.position = self.position.dot(self.lattice)
            self.isDirect = False

    def c2d(self):
        # covert Cartesian coordinate to Direct coordinate
        if self.isDirect is False:
            self.position = self.position.dot(self.reciprocal)
            self.isDirect = True

    def normalize(self, diff=False):
        # move the atoms to 0 and 1 or -0.5 and 0.5 according to periodic boundary conditions
        isDirect = self.isDirect
        self.c2d()
        upper_bound = 0.5 if diff else 1
        lower_bound = -0.5 if diff else 0
        # in case the position is out of the boundary
        while np.any(self.position >= upper_bound) or np.any(
            self.position < lower_bound
        ):
            self.position = np.where(
                self.position >= upper_bound, self.position - 1, self.position
            )
            self.position = np.where(
                self.position < lower_bound, self.position + 1, self.position
            )

        if isDirect is False:
            self.d2c()

    def move(self, vector, diff=False):
        # normally, diff is False, and for distance calculation, i.e. move the center to (0, 0, 0), diff is True
        poscar_copy = self.copy()
        poscar_copy.position += vector
        poscar_copy.normalize(diff)

        return poscar_copy

    def __add__(self, poscar):
        poscar_copy = self.copy()
        poscar_copy.position += poscar.position
        poscar_copy.normalize()

        return poscar_copy

    def __sub__(self, poscar):
        poscar_copy = self.copy()
        poscar_copy.position -= poscar.position
        poscar_copy.normalize(diff=True)

        return poscar_copy

    def __mul__(self, scaling_factor):
        poscar_copy = self.copy()
        # ideally, the position of poscar being scaled should be all close to zero, therefore there is no need to normalize it
        poscar_copy.position *= scaling_factor

        return poscar_copy

    def __rmul__(self, scale):
        return self * scale

    def distance(self, vector):
        # set position as (0, 0, 0) and calculate the distance from the position
        distance_list = np.linalg.norm(
            self.move(-vector, True).position.dot(self.lattice), axis=1
        )

        return distance_list

    def random(self, amplitude=0.3):
        # add random noise to the position
        poscar_copy = self.copy()
        poscar_copy.d2c()
        amplitude_array = np.random.rand(poscar_copy.position.shape[0]) * amplitude
        theta = np.random.rand(poscar_copy.position.shape[0]) * 2 * np.pi
        phi = np.random.rand(poscar_copy.position.shape[0]) * np.pi
        poscar_copy.position[:, 0] += amplitude_array * np.sin(phi) * np.cos(theta)
        poscar_copy.position[:, 1] += amplitude_array * np.sin(phi) * np.sin(theta)
        poscar_copy.position[:, 2] += amplitude_array * np.cos(phi)
        poscar_copy.c2d()

        return poscar_copy

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="show the distance of atoms in POSCAR file"
    )
    parser.add_argument("poscar", default="POSCAR", help="the name of POSCAR type file")
    parser.add_argument(
        "-a", "--atom_index", default=0, type=int, help="the center atom index"
    )
    parser.add_argument(
        "-r", "--random", default=0, type=float, help="the random noise amplitude"
    )
    args = parser.parse_args()
    poscarPath = args.poscar
    atom_index = args.atom_index
    random = args.random

    p = Poscar(poscarPath)
    if random > 0:
        p = p.random(random)
        # back up the original file
        os.rename(poscarPath, poscarPath + ".bak")
    p.write(poscarPath)

    distance_list = p.distance(p.position[atom_index])
    argsort = np.argsort(distance_list)[::-1]
    sorted_distance_list = distance_list[argsort]
    sorted_label = np.array(p.label)[argsort]

    sorted_element = [label[0] for label in sorted_label]
    sorted_index = [label[1] for label in sorted_label]
    sorted_all_index = [label[2] for label in sorted_label]

    df = pd.DataFrame(
        {
            "element": sorted_element,
            "index": sorted_index,
            "all_index": sorted_all_index,
            "distance": sorted_distance_list,
        }
    )

    print(df)