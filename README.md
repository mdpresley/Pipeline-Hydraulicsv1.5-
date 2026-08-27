# CO2 Pipeline Model V19 - Input State Fixed

Fixes:
- Input values no longer reset when navigating away from INPUTS.
- Inputs use temporary widget keys and permanent model_* state keys.
- APPLY INPUTS explicitly commits the operating case.
- Applied values are also written to URL query parameters so a refresh can restore the case.
- Hydraulics and Map clearly show the ACTIVE CASE.
- Future Class VI mode now visibly reports whether relief is active and how much flow goes to Class VI.
- At the baseline 8.7 MMSCFD case, Class VI relief can legitimately be 0 because the Stuart branch is at the 1350 psig basis. Raising total flow in Future mode causes relief to Class VI.
