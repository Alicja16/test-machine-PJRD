from pathlib import Path
from models import File_params, PJRD_Encoders, JPEG_params

QUALITIES = [70, 75, 80, 85]

# BJONTEGAARD_Q = [70, 75, 80, 85]

# [2, 50, 60, 80, 85, 90]

TO_TEST_DIR = Path("data_examples")


FILES_TO_TEST = [
    # "baboon.png",
    "BirdsInCage_1920x1080_60_8bit_444.rgb",
    "DucksAndLegs_1920x1080_60_8bit_444.rgb",
    "EBULupoCandlelight_1920x1080_50fps_8bps.rgb",
    "EBURainFruits_1920x1080_50_8bit_444.rgb",
    "Kimono1_1920x1080_24_8bit_444.rgb",
    "OldTownCross_1920x1080_50_8bit_444.rgb",
    "ParkScene_1920x1080_24_8bit_444.rgb",
    "VenueVu_1920x1080_30_8bit_444.rgb",
]



CODECS = [
    # PJRD_Encoders(
    #     name = "Base",
    #     path = Path("encoders") / "base" / "PJRD-BASE.exe",
    #     chroma_sub = ["444", "422", "420"]
    #     ),

    # PJRD_Encoders(
    #         name = "RGB",
    #         path = Path("encoders") / "rgb" / "PJRD-RGB.exe",
    #         chroma_sub = ["444"]
    #     ),

    # PJRD_Encoders(
    #     name = "RGB-lambda-1",
    #     path = Path("encoders") / "rgb" / "PJRD-RGB-lambda-1.exe",
    #     chroma_sub = ["444"],
    #     lambda_est_mode="Exhaustive"
    #     )
    PJRD_Encoders(
        name = "RGB-444-422-420-lambda",
        path = Path("encoders") / "rgb" / "PJRD-RGB-444-422-420-lambda.exe",
        chroma_sub = ["444", "422", "420"],
        lambda_est_mode="Exhaustive"
        ),
]


FILES = {
    "baboon.png": File_params(
        InputFile=TO_TEST_DIR / "baboon.png",
        FileFormat="PNG",
        PictureSize="512x512",
        PictureWidth=512,
        PictureHeight=512,
    ),

    "BirdsInCage_1920x1080_60_8bit_444.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "BirdsInCage_1920x1080_60_8bit_444.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=60,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "DucksAndLegs_1920x1080_60_8bit_444.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "DucksAndLegs_1920x1080_60_8bit_444.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=60,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "EBULupoCandlelight_1920x1080_50fps_8bps.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "EBULupoCandlelight_1920x1080_50fps_8bps.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=50,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "EBURainFruits_1920x1080_50_8bit_444.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "EBURainFruits_1920x1080_50_8bit_444.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=50,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "Kimono1_1920x1080_24_8bit_444.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "Kimono1_1920x1080_24_8bit_444.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=24,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "OldTownCross_1920x1080_50_8bit_444.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "OldTownCross_1920x1080_50_8bit_444.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=50,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "ParkScene_1920x1080_24_8bit_444.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "ParkScene_1920x1080_24_8bit_444.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=24,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "VenueVu_1920x1080_30_8bit_444.rgb": File_params(
        InputFile=Path(TO_TEST_DIR) / "VenueVu_1920x1080_30_8bit_444.rgb",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=30,
        PictureType="RGB",
        BitDepth=8,
        ChromaFormat="444",
        StartFrame=0,
        # NumberOfFrames=1,
    ),

    "ParkScene_1920x1080_24_8bps_cf444_bt709.yuv": File_params(
        InputFile=Path(TO_TEST_DIR) / "ParkScene_1920x1080_24_8bps_cf444_bt709.yuv",
        FileFormat="RAW",
        PictureSize="1920x1080",
        PictureWidth=1920,
        PictureHeight=1080,
        FrameRate=24,
        PictureType=None,
        StartFrame=0,
        # NumberOfFrames=1,
    )

    # "ParkScene_1920x1080_24_8bps_cf422_bt709.yuv": File_params(
    #     InputFile=Path(TO_TEST_DIR) / "ParkScene_1920x1080_24_8bps_cf422_bt709.yuv",
    #     FileFormat="RAW",
    #     PictureSize="1920x1080",
    #     PictureWidth=1920,
    #     PictureHeight=1080,
    #     FrameRate=24,
    #     PictureType=None,
    #     BitDepth=8,
    #     ChromaFormat="422",
    #     StartFrame=0,
    #     NumberOfFrames=1,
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
