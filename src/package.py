from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("src", "tests", "configs", "results", "figures")
FILES = ("README.md", "Makefile", "requirements.txt")
CHANGES = {
    "README.md": (("figures/", "plots/"), ("../mophongwsn", "demo/mophongwsn")),
    "Makefile": (("../mophongwsn", "demo/mophongwsn"),),
    "src/final_figures.py": (('ROOT / "figures/', 'ROOT / "plots/'),),
    "src/report_figures.py": (('ROOT / "figures/', 'ROOT / "plots/'),),
    "src/sprint7.py": (('ROOT / "figures/', 'ROOT / "plots/'),),
    "src/plot_topology.py": (('root / "figures"', 'root / "plots"'),),
    "src/web_traces.py": (('ROOT.parent / "mophongwsn', 'ROOT / "demo/mophongwsn'),),
}
WEB_CHANGES = {"README.md": (("thư mục `wsn` đặt bên cạnh", "thư mục gốc của bài nộp"), ("../wsn", "../.."))}
STRUCTURE = """## Cấu trúc thư mục

| Thư mục | Nội dung |
| --- | --- |
| `report/` | Báo cáo (có bảng phân công) và slide |
| `src/` | Mã nguồn bộ mô phỏng, năm giao thức, thí nghiệm và script vẽ hình |
| `tests/` | Kiểm thử tự động |
| `configs/` | File cấu hình |
| `results/` | Kết quả dạng CSV và JSON, kết quả dùng trong báo cáo nằm ở `results/final/` |
| `plots/` | Hình vẽ từ kết quả |
| `demo/` | Web mô phỏng, ảnh chụp và log chạy thử |

Mở `demo/mo_phong.html` bằng trình duyệt để xem web mô phỏng mà không cần cài đặt.

"""


def listed(folder: Path) -> list[Path]:
    output = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            cwd=folder, check=True, capture_output=True, text=True).stdout
    return [Path(name) for name in output.split("\0") if name and (folder / name).is_file()]


def rewrite(path: Path, changes) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in changes:
        if old not in text:
            raise ValueError(f"{path.name}: expected to find {old!r}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8", newline="\n")


def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def build(target: Path, report: Path, slides: Path, web: Path, evidence: Path) -> None:
    for name in listed(ROOT):
        if name.parts[0] in FOLDERS or str(name) in FILES:
            copy(ROOT / name, target / ("plots" if name.parts[0] == "figures" else "") / (
                Path(*name.parts[1:]) if name.parts[0] == "figures" else name))
    for name, changes in CHANGES.items():
        rewrite(target / name, changes)
    rewrite(target / "README.md", [("## Công nghệ sử dụng\n", f"{STRUCTURE}## Công nghệ sử dụng\n")])
    copy(report, target / "report/BAO_CAO.pdf")
    for suffix in (".pdf", ".pptx"):
        copy(slides.with_suffix(suffix), target / f"report/SLIDE{suffix}")
    for name in listed(web):
        copy(web / name, target / "demo/mophongwsn" / name)
    for name, changes in WEB_CHANGES.items():
        rewrite(target / "demo/mophongwsn" / name, changes)
    copy(web / "dist/index.html", target / "demo/mo_phong.html")
    if evidence.is_dir():
        shutil.copytree(evidence, target / "demo", dirs_exist_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect the submission folder and its zip file.")
    parser.add_argument("--semester", required=True, help="Semester code announced by the class")
    parser.add_argument("--report", type=Path, required=True, help="Report PDF")
    parser.add_argument("--group", default="05")
    parser.add_argument("--topic", default="15")
    parser.add_argument("--slides", type=Path, default=ROOT / "docs/slide/WSN - Nhóm 5.pdf")
    parser.add_argument("--web", type=Path, default=ROOT.parent / "mophongwsn")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "nop_bai")
    args = parser.parse_args()
    target = args.output_dir / f"ET4230_HK{args.semester}_N{args.group}_D{args.topic}"
    if target.exists():
        parser.error(f"{target} already exists; move it aside first")
    build(target, args.report, args.slides, args.web, args.output_dir / "minh_chung")
    archive = shutil.make_archive(str(target), "zip", args.output_dir, target.name)
    print(f"Wrote {archive} ({Path(archive).stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
