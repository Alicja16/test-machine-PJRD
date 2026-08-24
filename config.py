from pathlib import Path
from models import File_params, PJRD_Encoders, JPEG_params

QUALITIES = [2, 50, 60, 80, 85, 90]

CODECS = [
    PJRD_Encoders(
        name = "Base",
        path = Path("encoders") / "base" / "PJRD-BASE.exe",
        chroma_sub = ["444", "422", "420"]
        ),

    PJRD_Encoders(
        name = "RGB",
        path = Path("encoders") / "rgb" / "PJRD-RGB.exe",
        chroma_sub = ["444"]
    )
]


FILES = {
    "baboon.png": File_params(
    InputFile=Path("to_test") / "baboon.png",
    FileFormat="PNG",
    PictureSize="512x512",
    PictureWidth=512,
    PictureHeight=512
    ),

    # "ParkScene_1920x1080_24_8bps_cf444_bt709.yuv": File_params(
    # InputFile=Path("to_test") / "ParkScene_1920x1080_24_8bps_cf444_bt709.yuv",
    # FileFormat="RAW",
    # PictureSize="1920x1080",
    # PictureWidth=1920,
    # PictureHeight=1080,
    # FrameRate=24,

    # PictureType=None,
    # BitDepth=8,
    # ChromaFormat="444",

    # StartFrame=0,
    # NumberOfFrames=-1,
    # )
}


JPEG_PARAMS = JPEG_params(
    OptQuantCoeffs=True,
    ProcessZeroCoeffs=True,
    OptEntropyTables=True,
    VerboseLevel=3,

    QuantTabLayout=None,
    RestartInterval=None,
    NumOptPassesBlock=None,
    NumOptPassesPic=None,
    LambdaEstMode=None,
    DistCalkMode=None,
    CalkPSNR=True,
)
