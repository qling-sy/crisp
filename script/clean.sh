# bash script to clean all files except INCAR POSCAR POTCAR KPOINTS

for i in *; do
    if [ "$i" != "INCAR" ] && [ "$i" != "POSCAR" ] && [ "$i" != "POTCAR" ] && [ "$i" != "KPOINTS" ]; then
        rm "$i"
    fi
done