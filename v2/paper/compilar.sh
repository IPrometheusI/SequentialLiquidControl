#!/bin/sh
cd "$(dirname "$0")" || exit 1
for i in 1 2 3; do pdflatex -interaction=nonstopmode -halt-on-error SequentialLiquidControl.tex > out.txt || { grep -n -A6 '^!' out.txt; exit 1; }; done
grep -nE "Overfull|undefined|LaTeX Warning|Missing character" out.txt; tail -3 out.txt
rm -f out.txt SequentialLiquidControl.aux SequentialLiquidControl.log SequentialLiquidControl.out
