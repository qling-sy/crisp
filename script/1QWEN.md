# vise: play with vasp files
`vise` is a Python project as a comprehensive tool for VASP (Vienna Ab initio Simulation Package) calculations, providing utilities for:

1. Generating VASP input files with suitable defaults
2. Analyzing calculation results for electronic band structures, density of states (DOS), effective masses, and optical absorption coefficients

The vise command-line tool can be invoked directly:

```bash
vise --help
```

This will display the available subcommands and their usage information.

The available subcommands are:

- `structure_info` (si): Shows structure information or conventional cell
- `get_poscar` (gp): Retrieves a POSCAR file from Materials Project Database
- `vasp_set` (vs): Constructs VASP input set
- `plot_band` (pb): Plots a band structure
- `plot_dos` (pd): Plots density of states
- `plot_diele_func` (pdf): Plots dielectric function and related quantities
- `effective_mass` (em): Calculates effective masses via BoltzTrap2
- `band_edge` (be): Calculates band edge positions

Each subcommand has its own set of options and arguments as shown in the help output.

## vise vasp_set
 
usage: vise vasp_set [-h] [-v VASPRUN] [-o OUTCAR] [-d DIRS [DIRS ...]]
                     [-p POSCAR]
                     [-t {structure_opt,structure_opt_rough,structure_opt_tight,cluster_opt,phonon_force,defect,defect_2d,band,dos,dielectric_dfpt,dielectric_finite_field,dielectric_function}]
                     [-x {pbe,pbesol,lda,scan,pbe0,hse}] [-k KPT_DENSITY]
                     [--potcar OVERRIDDEN_POTCAR [OVERRIDDEN_POTCAR ...]]
                     [-uis USER_INCAR_SETTINGS [USER_INCAR_SETTINGS ...]]
                     [-pd PREV_DIR] [--options OPTIONS [OPTIONS ...]]
                     [--uniform_kpt_mode]
                     [--file_transfer FILE_TRANSFER_TYPE [FILE_TRANSFER_TYPE ...]]

Constructs vasp input set

options:
  -h, --help            show this help message and exit
  -v VASPRUN, --vasprun VASPRUN
                        vasprun.xml file name. (default: vasprun.xml)
  -o OUTCAR, --outcar OUTCAR
                        OUTCAR file name. (default: OUTCAR)
  -d DIRS [DIRS ...], --dirs DIRS [DIRS ...]
                        Directory paths to be parsed. (default: [PosixPath('/mnt/shared/home/2sidesniddle/vasp/diamond')])
  -p POSCAR, --poscar POSCAR
                        POSCAR-type input structure file name. (default: None)
  -t {structure_opt,structure_opt_rough,structure_opt_tight,cluster_opt,phonon_force,defect,defect_2d,band,dos,dielectric_dfpt,dielectric_finite_field,dielectric_function}
                        Task name. (default: structure_opt)
  -x {pbe,pbesol,lda,scan,pbe0,hse}
                        Exchange-correlation (XC) interaction. (default: pbe)
  -k KPT_DENSITY, --kpt_density KPT_DENSITY
                        K-point density in Angstrom along each direction.
                        Defaults of metal and insulators are 5.0, and 2.5.
                        (default: None)
  --potcar OVERRIDDEN_POTCAR [OVERRIDDEN_POTCAR ...]
                        User specifying POTCAR set. E.g., Mg_pv O_h (default:
                        [])
  -uis USER_INCAR_SETTINGS [USER_INCAR_SETTINGS ...], --user_incar_settings USER_INCAR_SETTINGS [USER_INCAR_SETTINGS ...]
                        Overwritten incar settings described with pairs of
                        INCAR tag names and values. These can also be set by
                        vise.yaml, but they are overwritten by this command
                        line options. (default: None)
  -pd PREV_DIR, --prev_dir PREV_DIR
                        Parse the previous calculations for better input
                        settings. (default: None)
  --options OPTIONS [OPTIONS ...]
                        Manual options used at CategorizedInputOptions class.
                        (default: None)
  --uniform_kpt_mode    Kpoints with uniform k-point sampling. The k-point
                        sampling mesh and centering are determined based on
                        the given lattice. Note that only when the angles are
                        90 degrees, the centering is shifted along the
                        perpendicular direction. This mode is useful when
                        calculating the supercells. (default: False)
  --file_transfer FILE_TRANSFER_TYPE [FILE_TRANSFER_TYPE ...]
                        File transfer which is used along with the prev_dir
                        argument and can be written with pairs of file names
                        and transfer types of m (move), c (copy) or l (link).
                        An example is: --file_transfer_type POSCAR c WAVECAR l
                        (default: None)

## Qwen Added Memories
- If have POSCAR, use `vise` to generate other VASP input files (INCAR, KPOINTS, POTCAR)
- Using pbesol functional for VASP calculations
- If you need to view the content of a file, you can try using `head` instead of `cat` to prevent excessive token usage due to long files.
- If have POSCAR, INCAR, KPOINTS, POTCAR, submit VASP calculation in directory abc with `cd abc; python /mnt/shared/home/2sidesniddle/vasp/diamond/run_vasp.py`, else generate VASP input files first.
