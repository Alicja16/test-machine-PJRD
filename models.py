from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class File_params:
    InputFile: Path
    FileFormat: str
    PictureSize: str
    PictureWidth: int
    PictureHeight: int

    FrameRate: int | None = None
    PictureFormat: str | None = None
    PictureType: str | None = None
    BitDepth: int | None = None
    ChromaFormat: str | None = None
    StartFrame: int | None = None
    NumberOfFrames: int | None = None
    

    def show_info(self):
        print(f"InputFile: {self.InputFile}")
        print(f"FileFormat: {self.FileFormat}")
        print(f"PictureSize: {self.PictureSize}")
        print(f"PictureWidth: {self.PictureWidth}")
        print(f"PictureHeight: {self.PictureHeight}")
        print(f"PictureFormat: {self.PictureFormat}")
        print(f"PictureType: {self.PictureType}")
        print(f"BitDepth: {self.BitDepth}")
        print(f"ChromaFormat: {self.ChromaFormat}")
        print(f"StartFrame: {self.StartFrame}")
        print(f"NumberOfFrames: {self.NumberOfFrames}")
        print(f"FrameRate: {self.FrameRate}")
        print("\n\n")



@dataclass(frozen=True)
class JPEG_params():
    OptQuantCoeffs : bool
    ProcessZeroCoeffs : bool
    OptEntropyTables : bool
    VerboseLevel : int

    QuantTabLayout : str | None = None
    RestartInterval : int | None = None
    NumOptPassesBlock : int | None = None
    NumOptPassesPic : int | None = None
    LambdaEstMode : str | None = None
    DistCalkMode : str | None = None
    CalkPSNR : bool | None = None
    

    # Value 	Behavior
    # 0 	final (average) metric values only
    # 1 	0 + configuration
    # 2 	1 + argc/argv
    # 3 	2 + time measurement
    # 4 	3 + per frame info + detailed time measurements
    # 5 	4 + build info
    # 6 	5 + optimization-related debug info

    def show_info(self):
        print(f"QuantTabLayout {self.QuantTabLayout}")
        print(f"ProcessZeroCoeffs {self.ProcessZeroCoeffs}")
        print(f"RestartInterval {self.RestartInterval}")
        print(f"OptQuantCoeffs {self.OptQuantCoeffs}")
        print(f"OptEntropyTables {self.OptEntropyTables}")
        print(f"NumOptPassesBlock {self.NumOptPassesBlock}")
        print(f"NumOptPassesPic {self.NumOptPassesPic}")
        print(f"LambdaEstMode {self.LambdaEstMode}")
        print(f"DistCalkMode {self.DistCalkMode}")
        print(f"CalkPSNR {self.CalkPSNR}")
        print(f"VerboseLevel {self.VerboseLevel}")
        print("\n\n")



@dataclass(frozen=True)
class PJRD_Encoders():
    name : str
    path : Path
    chroma_sub : list[str]
    lambda_est_mode: str | None = None

    def show_info(self):
        print(f"Codec: {self.name}")
        print(f"Path: {self.path}")
        print(f"Chroma sub: {self.chroma_sub}")
        print("\n\n")

@dataclass(frozen=True)
class Test_Job():
    file_name: str
    codec_name: str
    chroma_sub: str
    quality: int

    test_dir: Path
    output_file: Path
    log_file: Path
    command: tuple[str, ...]
    
    recon_file: Path | None = None
    
    



# ----------------------------------------------------------------------------
# MAPS 
# ----------------------------------------------------------------------------

FILE_PARAMS_MAP = {
    "-i": "InputFile",
    "-ff": "FileFormat",
    "-ps": "PictureSize",
    "-pw": "PictureWidth",
    "-ph": "PictureHeight",
    "-pt": "PictureType",
    "-bd": "BitDepth",
    "-sf": "StartFrame",
    "-nf": "NumberOfFrames",
    "-fr": "FrameRate"
}

JPEG_PARAMS_MAP = {
    "-qtl": "QuantTabLayout",
    "-ri": "RestartInterval",
    "-oqc": "OptQuantCoeffs",
    "-pzc": "ProcessZeroCoeffs",
    "-oet": "OptEntropyTables",
    "-npb": "NumOptPassesBlock",
    "-npp": "NumOptPassesPic",
    "-lem": "LambdaEstMode",
    "-dcm": "DistCalkMode",
    "-cp": "CalkPSNR",
    "-v": "VerboseLevel",
}