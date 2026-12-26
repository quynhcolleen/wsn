import subprocess

import pytest

from src import package


def test_rewrite_stops_when_a_path_has_changed(tmp_path):
    path = tmp_path / "README.md"
    path.write_text("figures/a.png", encoding="utf-8")
    package.rewrite(path, [("figures/", "plots/")])
    assert path.read_text(encoding="utf-8") == "plots/a.png"
    with pytest.raises(ValueError, match="expected to find"):
        package.rewrite(path, [("figures/", "plots/")])


@pytest.mark.skipif(not (package.ROOT / ".git").exists(), reason="Packaging needs the git checkout")
def test_build_leaves_out_ignored_files_and_moves_figures(tmp_path):
    web = tmp_path / "web"
    (web / "dist").mkdir(parents=True)
    (web / "dist/index.html").write_text("page", encoding="utf-8")
    (web / ".gitignore").write_text("dist/\n", encoding="utf-8")
    (web / "README.md").write_text("thư mục `wsn` đặt bên cạnh, ../wsn", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=web, check=True)
    for name in ("report.pdf", "slides.pdf", "slides.pptx"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    target = tmp_path / "out"
    package.build(target, tmp_path / "report.pdf", tmp_path / "slides.pdf", web, tmp_path / "none")
    assert {path.name for path in target.iterdir()} == {
        "README.md", "Makefile", "requirements.txt", "src", "tests", "configs", "results", "plots", "report", "demo"}
    assert {path.name for path in (target / "report").iterdir()} == {"BAO_CAO.pdf", "SLIDE.pdf", "SLIDE.pptx"}
    assert not list(target.rglob(".checkpoints")) and not list(target.rglob("__pycache__"))
    assert (target / "plots/final/paired_fnd.png").is_file()
    assert 'ROOT / "plots/final"' in (target / "src/final_figures.py").read_text(encoding="utf-8")
    assert (target / "demo/mo_phong.html").read_text(encoding="utf-8") == "page"
    assert not (target / "demo/mophongwsn/dist").exists()
