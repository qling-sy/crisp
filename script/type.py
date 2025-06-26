from pymatgen.io.vasp import Incar, Kpoints

incar = Incar.from_file("INCAR")
kpoints = Kpoints.from_file("KPOINTS")
if incar.get("LNONCOLLINEAR", False) or incar.get("LSORBIT", False):
	vasp_exec = "ncl"
elif kpoints.style.name == "Gamma" and kpoints.kpts == [(1,1,1)] and kpoints.kpts_shift == (0, 0, 0):
	vasp_exec = "gam"
else:
	vasp_exec = "std"
print(vasp_exec)
