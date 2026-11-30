# Algorithm references

Every coefficient used at runtime is either copied from a published table or is a sample of a published formula. None were fitted on this project.

## 1. Encoded RGB is not linear light

IEC 61966-2-1:1999 defines sRGB. A code value of 0.5 is not half the light of 1.0. The decode is the piecewise function with threshold 0.04045, slope 12.92, offset 0.055, scale 1.055, and exponent 2.4. The encode uses threshold 0.0031308 and the inverse.

Viénot, Brettel, and Mollon (1999) already required a gamma decode (they used an exponent of 2.2 for the CRT they assumed) before cone calculations. Skipping that step changes the picture enough to spoil a perceptual comparison. This code uses the IEC sRGB curve rather than a single 2.2 power, because the PC images are sRGB.

The hot path looks up that formula. There are 256 entries for uint8 inputs and 65536 entries for linear outputs. Both tables are built by calling the formula.

## 2. Simulation: Machado, Oliveira, and Fernandes (2009)

Gustavo M. Machado, Manuel M. Oliveira, and Leandro A. F. Fernandes, "A Physiologically-based Model for Simulation of Color Vision Deficiency," IEEE Transactions on Visualization and Computer Graphics, 15(6), 1291–1298, 2009.

The authors publish one 3x3 matrix per deficiency and severity. Their supplement is Table 1 at:

https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html

`src/colorsight/core/matrices.py` transcribes that table for protan, deutan, and tritan at severities 0.0, 0.1, …, 1.0. Severity 0 is identity. Severity 1 is their dichromacy matrix. For a severity that is not on a knot, the two neighboring matrices are linearly interpolated. The authors describe that interpolation as a fast approximation and give the 0.873 example (blend 0.8 and 0.9 with weight 0.73).

The matrix is applied to linear RGB, then the result is clipped and encoded. The paper's matrix comes from integrating primary spectra, which scale with linear channel amount. Applying it to gamma-encoded code values is a different operation, and this code does not do that.

The paper treats tritanomaly as a wavelength-shift approximation and is more reserved about tritanopia than about protan and deutan. The severity-1 tritan row is still their published matrix, and it is used as published. It is not a stronger claim than the paper makes.

These matrices are not the 3x3 "Viénot" matrices that circulate in blogs, including the tritan matrix often written as about `(0.95, 0.05, 0)`. Viénot 1999 does not define a tritan map. Those numbers are not in this repository.

Brettel, Viénot, and Mollon (1997) project LMS onto planes anchored at 475 nm and 575 nm for protan and deutan, and 485 nm and 660 nm for tritan. Machado's model is the one implemented, because it already covers anomalous trichromacy and dichromacy as one matrix and is the form a shader can upload.

## 3. Daltonization: Fidaner, Lin, and Ozguven (2005)

Onur Fidaner, Poliang Lin, and Nevran Ozguven, "Analysis of Color Blindness," Stanford PSYCH 221, 2005.

http://acorn.stanford.edu/psych221/projects/2005/ofidaner/project_report.pdf

The report's method:

1. Simulate the deficiency.
2. `error = original - simulated`. That is the contrast the simulation removed.
3. Multiply the error by a fixed redistribution matrix so the removed contrast is carried into channels that deficiency still uses.
4. Add the result to the original.

The redistribution matrices used here, including the weight 0.7, are the matrices published with that algorithm:

```
protan  0 0 0     deutan  1 0.7 0     tritan  1 0 0.7
        0.7 1 0           0 0 0               0 1 0.7
        0.7 0 1           0 0.7 1             0 0 0
```

This project did not refit 0.7. Strength is a separate scale on the whole added term. At strength 1 the added term is the Fidaner shift. At strength 0 nothing is added.

Two deliberate differences from the 2005 demo:

- The error is computed in linear light from the Machado simulation, not from their gamma-unaware LMS demo.
- The report says the transform maps the lost information into the visible side of the spectrum. It does not say the result restores typical color vision. This software does not say that either.

## 4. What the numbers mean, and what they do not

A model distance is the Euclidean distance between two RGB triples after a transform in this program. On three diagnostic pairs that the severity-1 model collapses, recoloring increased that distance. The pairs were picked in this repository from a coarse RGB grid. They are not a standard clinical plate, and the increase is not a measurement of a person.

`colorsight calibrate` asks the person at this monitor which confusion-axis pair still looks the same. The resulting percent is the Machado severity that fits those answers. It is not an anomaloscope result, not a plate test, and not a diagnosis. The display is not a calibrated instrument.

Ingling and Tsou (1977) supply the opponent stage inside Machado's derivation. This code does not re-derive their cone integrals. The authors already published the RGB matrices that include that stage.

## 5. References

- IEC 61966-2-1:1999. Multimedia systems and equipment — Colour measurement and management — Part 2-1: Colour management — Default RGB colour space — sRGB.
- Brettel, H., Viénot, F., and Mollon, J. D. (1997). Computerized simulation of color appearance for dichromats. J. Opt. Soc. Am. A 14(10), 2647–2655.
- Viénot, F., Brettel, H., and Mollon, J. D. (1999). Digital video colourmaps for checking the legibility of displays by dichromats. Color Research & Application 24(4), 243–252.
- Machado, G. M., Oliveira, M. M., and Fernandes, L. A. F. (2009). A physiologically-based model for simulation of color vision deficiency. IEEE TVCG 15(6), 1291–1298. https://doi.org/10.1109/TVCG.2009.113
- Fidaner, O., Lin, P., and Ozguven, N. (2005). Analysis of Color Blindness. Stanford PSYCH 221 project report.
- Ingling, C. R. Jr. and Tsou, B. H.-P. (1977). Orthogonal combination of the three visual channels. Vision Research 17(9), 1075–1082.
