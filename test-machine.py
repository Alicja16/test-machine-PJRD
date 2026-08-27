from pathlib import Path
from config import FILES, CODECS, QUALITIES, JPEG_PARAMS, FILES_TO_TEST
from models import FILE_PARAMS_MAP, JPEG_PARAMS_MAP, Test_Job
import subprocess


TO_TEST_DIR = Path("data_examples")
RESULTS_DIR = Path("results")


def params_to_args(params, params_map):
    args = []

    for flag, attribute in params_map.items():
        value = getattr(params, attribute)

        if value is not None:
            if isinstance(value, bool):
                value = int(value)

            args.extend([flag, str(value)])

    return args


def run_job(job):
    print(
        f"\nUruchamiam: "
        f"{job.file_name} | "
        f"{job.codec_name} | "
        f"{job.chroma_sub} | "
        f"Q{job.quality}"
    )

    with open(job.log_file, "w", encoding="utf-8") as log:
        result = subprocess.run(
            job.command,
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True
        )

    return result.returncode


jpeg_args = params_to_args(JPEG_PARAMS, JPEG_PARAMS_MAP)

jobs = []


# -----------------------------------------------------------------------------------------
# MAIN LOOP
# -----------------------------------------------------------------------------------------

files = [
    TO_TEST_DIR / file_name
    for file_name in FILES_TO_TEST
]

for file in files:
    if file.is_file():
        params = FILES[file.name]
        file_args = params_to_args(params, FILE_PARAMS_MAP)

        # print(f"\nPlik: {file.name}")
        file_ext = str(file.name).rsplit(".", 1)[1]

        for codec in CODECS:
            codec.show_info()
            codec_args = []

            if codec.lambda_est_mode is not None:
                codec_args.extend(["-lem", codec.lambda_est_mode])

            for chroma_sub in codec.chroma_sub:
                for quality in QUALITIES:
                    quality_args = ["-q", str(quality)]
                    chroma_args = ["-cf", chroma_sub]

                    test_dir = (RESULTS_DIR/ file.stem/ codec.name/ chroma_sub/ f"Q{quality}")

                    test_dir.mkdir(parents=True, exist_ok=True)

                    # if file_ext == "yuv":
                    output_file = test_dir / f"output_{codec.name}_{chroma_sub}_Q{quality}.mjpeg"
                    # else:
                        # output_file = test_dir / f"output_{codec.name}_{chroma_sub}_Q{quality}.jpeg"
                    # recon_file = test_dir / f"recon_{codec.name}_{chroma_sub}_Q{quality}.{file_ext}"
                    log_file = test_dir / f"log_{codec.name}_{chroma_sub}_Q{quality}.txt"

                    output_args = [
                        "-o", str(output_file),
                        # "-r", str(recon_file)
                    ]

                    command = [
                        str(codec.path),
                        *file_args,
                        *output_args,
                        *chroma_args,
                        *quality_args,
                        *jpeg_args,
                        *codec_args,
                    ]

                    job = Test_Job(
                        file_name=file.name,
                        codec_name=codec.name,
                        chroma_sub=chroma_sub,
                        quality=quality,

                        test_dir=test_dir,
                        output_file=output_file,
                        # recon_file=recon_file,
                        log_file=log_file,

                        command=tuple(command),
                    )

                    jobs.append(job)

                    # print("\nCOMMAND:")
                    # print(subprocess.list2cmdline(command))




print(f"\nWygenerowano zleceń: {len(jobs)}")

for job in jobs:
    return_code = run_job(job)
    print(job.command)
    print(f"PJRD zakończył się kodem: {return_code}")

# return_code = run_job(jobs[0])
# print(jobs[0].command)
# print(f"PJRD zakończył się kodem: {return_code}")