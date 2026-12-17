# Label printer dependencies

The backend pins `brother-label==2.0a8` for PT-P900W network printing. Django renders the text test label as a monochrome raster image with Pillow, and `brother-label` sends that image to the configured printer. The Brother package does not bundle Pillow as a runtime dependency, so both are listed explicitly in `backend/requirements.txt`.

The package metadata identifies `brother-label` as GPLv3-or-later and classifies the 2.0a8 release as a pre-release. Its project page says the API is being reworked and should not be considered stable. PT-P900W is listed as supported, but that status does not mean a user has verified the model. The integration therefore needs a manual proof print on the deployed printer and tape before physical compatibility is treated as confirmed.

## Pager QR labels

The backend also pins `qrcode==8.2`, as documented for Radio Asset Management in
[brother-qr-label-printing.md](brother-qr-label-printing.md). Pillow draws images
but cannot encode QR data; the existing browser scanning library decodes rather
than providing the backend QR encoder needed for network printing.

The shared renderer uses the full stored FirePlan QR URL (no reconstructed
identifier), automatic QR version, error correction M, four-module quiet zone,
and the largest integral module scale that fits the supported printer's raster.
The nominal preview is 255 × 255 px at 360 DPI (18 × 18 mm), black on yellow.
For the PT-P900W, the pinned Brother library defines 234 printable dots across
18 mm tape and a 14-dot feed margin. The monochrome raster is 234 × 227 px
(255 nominal longitudinal dots minus two 14-dot feed margins) to avoid the
driver automatically resizing the QR modules and to target an 18 mm cut length.
The actual tape color comes from the fitted cartridge. Printer firmware, feed,
cut and scan-readability need a physical proof print.

## Tape selection and status detection

Tape width is not persisted on the printer configuration. Pager QR print jobs
always use 18 mm. For text test labels, the operator selects the loaded width
(12, 18, 24 or 36 mm: media IDs supported by the pinned PT-P900W driver).
The optional idle-printer detection button sends only a Brother status request
(`ESC i S`) over the configured TCP port and reads a 32-byte status frame with
a two-second timeout. It does not initialize/reset the printer or print a label.
The status reports media width and raw media/color IDs; the operator confirms the
width. If no status response is available, manual selection remains possible.
The Brother network backend does not guarantee readback; test with real hardware.
See the [Brother raster command reference](https://download.brother.com/welcome/docp100407/cv_ptp900_eng_raster_102.pdf).

## Manual hardware check

- [ ] Pending: print a test label from the deployed application on a PT-P900W and record the printer, tape width, date, and result here.
- [ ] Pending: print and measure one pager QR label on 18 mm black-on-yellow tape and scan it back to the exact stored FirePlan URL.
- Result: not yet checked; automated tests use a mocked driver and do not contact hardware.

Sources:

- [brother-label 2.0a8 on PyPI](https://pypi.org/project/brother-label/2.0a8/)
- [brother-label source repository](https://github.com/fuzeman/brother-label)
