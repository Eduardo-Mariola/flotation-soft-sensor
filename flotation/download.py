"""Download the raw file and verify its hash. Usage: python -m flotation.download"""
import hashlib
import urllib.request

from flotation.config import MD5, RAW_FILE, SHA256, URL


def file_hash(path, algorithm):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def verify(path):
    for algorithm, expected in (("md5", MD5), ("sha256", SHA256)):
        found = file_hash(path, algorithm)
        if found != expected:
            raise ValueError(f"{path}: {algorithm} is {found}, expected {expected}")


def main():
    if not RAW_FILE.exists():
        RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
        partial = RAW_FILE.with_suffix(".part")
        print(f"Downloading {URL} (185 MB)")
        urllib.request.urlretrieve(URL, partial)
        verify(partial)
        partial.replace(RAW_FILE)
    verify(RAW_FILE)
    print(f"Verified {RAW_FILE}")


if __name__ == "__main__":
    main()
