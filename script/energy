#!/bin/bash

awk '/E0/' OSZICAR >temp.e

gnuplot <<EOF
set term dumb
set title 'Energy of each ionic step'
set xlabel 'Ionic steps'
set ylabel 'Energy(eV)'
plot 'temp.e' u 1:5 w l  t "Energy in eV"
EOF

rm temp.e
