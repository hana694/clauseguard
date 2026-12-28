"""Turn a pasted contract or a PDF into sentences like the ones the model was trained on."""
import io
import re

ABBREV = {"inc", "ltd", "llc", "corp", "co", "e.g", "i.e", "etc", "no", "art", "sec", "mr", "mrs", "ms", "dr", "vs", "u.s", "u.k", "approx"}
MIN_WORDS, MAX_CHARS = 4, 200_000


def read_pdf(data: bytes) -> str:
    from pypdf import PdfReader
    text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    return re.sub(r"(?<=[a-z,;])\n(?=[a-z])", " ", text)  # rejoin lines that were only wrapped


def split_sentences(text: str) -> list[str]:
    text = text[:MAX_CHARS].replace("\u00a0", " ").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    out = []
    for line in re.split(r"\n+", text):
        line = re.sub(r"\s+", " ", line).strip()
        start = 0
        for m in re.finditer(r"[.!?;][\"')\]]*\s+(?=[A-Z0-9\"'(\[])", line):
            word = line[start:m.start()].split(" ")[-1].lower().strip("(\"'")
            if line[m.start()] == "." and (word in ABBREV or re.fullmatch(r"[a-z]|\d+(\.\d+)*", word)):
                continue  # "Inc. ", "4.2. " are not sentence ends
            out.append(line[start:m.end()].strip())
            start = m.end()
        out.append(line[start:].strip())
    return [s for s in out if len(re.findall(r"[A-Za-z]+", s)) >= MIN_WORDS]
