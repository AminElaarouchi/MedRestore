# Microscopy test images

These four 384 × 384 PNG pairs add a larger-input test. Upload `noisy.png` and use `clean-reference.png` from the same folder for comparison. References are crops from the original images. Only the matched noisy copies have added noise.

| Pair | Source | Added noise | Seed |
| --- | --- | --- | ---: |
| [Stained glands, Gaussian](ihc-glands-gaussian/) | CMMI, IHC image | Gaussian, SD 14 | 1431 |
| [Stained glands, impulse](ihc-glands-impulse/) | CMMI, IHC image | Salt and pepper, 4% of pixels in expectation | 1432 |
| [Quantitative phase cell, Gaussian](phase-cell-gaussian/) | Müller et al., quantitative phase image | Gaussian, SD 20 | 1433 |
| [Quantitative phase cell, impulse](phase-cell-impulse/) | Müller et al., quantitative phase image | Salt and pepper, 7% of pixels in expectation | 1434 |

The [scikit-image IHC image](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.immunohistochemistry) was acquired at the Center for Microscopy and Molecular Imaging (CMMI). Its documentation lists no known copyright restrictions. The [scikit-image cell image](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.cell) is dedicated to the public domain under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
