# Third-party notices

ColorSight XR's own code in this repository was written for this project. It does not copy the 2023 Dongguk University capstone repository. Algorithms below are independent implementations of published methods. The papers and the Meta sample are not redistributed here.

## Runtime dependencies

| Software | Version used in the first measured run | License |
| --- | --- | --- |
| Python | 3.11.9 | PSF License |
| NumPy | 2.4.6 | BSD 3-Clause |
| OpenCV (`opencv-python`) | 5.1.0 | Apache License 2.0 |
| pytest | 9.2.0 (development only) | MIT |
| ModernGL | 5.13.0 | MIT |
| glcontext | 3.2.0 | MIT |

Install pins are minimum versions in `pyproject.toml`. The versions above are what this machine actually imported on 2026-11-30.

## Algorithms

These are mathematical methods, not vendored source files.

- IEC 61966-2-1:1999. sRGB transfer function and the meaning of encoded RGB versus linear light. The 256-entry and 65536-entry tables in `src/colorsight/core/color_space.py` are samples of that formula.
- Gustavo M. Machado, Manuel M. Oliveira, and Leandro A. F. Fernandes, "A Physiologically-based Model for Simulation of Color Vision Deficiency," IEEE Transactions on Visualization and Computer Graphics 15(6), 2009, pp. 1291–1298. Simulation matrices are the authors' public Table 1: https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html
- Onur Fidaner, Poliang Lin, and Nevran Ozguven, "Analysis of Color Blindness," Stanford PSYCH 221 project report, 2005. Daltonization is the error-redistribution method described there. Report: http://acorn.stanford.edu/psych221/projects/2005/ofidaner/project_report.pdf
- Françoise Viénot, Hans Brettel, and John D. Mollon, "Digital Video Colourmaps for Checking the Legibility of Displays by Dichromats," Color Research & Application 24(4), 1999, pp. 243–252. Used as the reason gamma must be decoded. Their colourmaps are not the matrices in this repository.
- Hans Brettel, Françoise Viénot, and John D. Mollon, "Computerized simulation of color appearance for dichromats," Journal of the Optical Society of America A 14(10), 1997, pp. 2647–2655. Prior dichromat-simulation model. Not reimplemented here.
- Carl R. Ingling Jr. and Brian Huong-Peng Tsou, "Orthogonal combination of the three visual channels," Vision Research 17(9), 1977, pp. 1075–1082. Opponent stage inside the Machado derivation. This repository uses Machado's published RGB matrices rather than recomputing that stage from spectra.

## Meta samples

The Quest notes in `docs/xr_feasibility.md` cite Meta's public documentation and the Passthrough Camera API samples at https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples. No file from that repository has been copied into this project. Read that repository's license before bringing any of its source in.
