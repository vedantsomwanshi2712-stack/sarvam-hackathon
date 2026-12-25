"""Cuts Anek (from google/fonts, saved as build/fonts/AnekLatin.ttf) into 51 widths, so a word can stretch."""
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont as I
from fontTools import subset
import os
o='build/fonts';os.makedirs(o,exist_ok=True)
f=TTFont('build/fonts/AnekLatin.ttf');print([(a.axisTag,a.minValue,a.maxValue) for a in f['fvar'].axes])
s=subset.Subsetter();s.populate(text='What if it waited?Take your time.0123456789');s.subset(f);f.save('build/fonts/sub.ttf')
for i in range(51): I(TTFont('build/fonts/sub.ttf'),{'wdth':75+i,'wght':600}).save(f'{o}/w{i}.ttf')
