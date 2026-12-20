# MedRestore test images

The first four pairs are synthetic. The [medical benchmark folder](05-medical-benchmark/) adds public chest X-ray, breast ultrasound, and retinal fundus images. Each reference matches the dimensions and alignment of the noisy image in its folder.

| Pair | Input | Use it to test |
| --- | --- | --- |
| [01-built-in-sample](01-built-in-sample/) | Grayscale PNG, 128 × 128 | The same pair as **Use sample pair** |
| [02-geometric-edges](02-geometric-edges/) | Grayscale PNG, 384 × 256 | Gaussian noise, sharp edges, and a rectangular input |
| [03-fine-lines](03-fine-lines/) | Grayscale PNG, 256 × 256 | Salt-and-pepper noise and fine detail |
| [04-color-jpeg](04-color-jpeg/) | RGB JPEG, 320 × 240 | Color JPEG upload, Gaussian noise, and compression |
| [05-medical-benchmark](05-medical-benchmark/) | Grayscale and RGB PNG, 64 × 64 | Nine public medical images with light, moderate, and strong noise |
| [06-medical-microscopy](06-medical-microscopy/) | Grayscale and RGB PNG, 384 × 384 | Four microscopy pairs with Gaussian and salt-and-pepper noise |

1. Open the [MedRestore workspace](http://localhost:4730/) and choose a `noisy.png` or `noisy.jpg`.
2. Select one or both models, then click **Run restoration**.
3. To see PSNR, SSIM, MSE, and error maps, choose `clean-reference.png` from the same folder, confirm alignment, and click **Compare results**. You can also compare without a reference to see the outputs and compute times.
