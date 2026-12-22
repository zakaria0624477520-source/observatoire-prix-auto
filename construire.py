"""Reconstruire l'application depuis les données de décembre 2026."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def main():
    # Les scripts de collecte existants écrivent leurs résultats à côté de leurs
    # entrées. Une copie temporaire permet de publier uniquement le résultat final.
    with TemporaryDirectory(dir=ROOT) as temp:
        modules = Path(temp) / "modules"
        shutil.copytree(ROOT / "modules", modules)
        previous = None
        for module, script, output in [
            ("comparateur", "construire.py", "Observatoire.html"),
            ("reseau", "construire_reseau.py", "Observatoire_reseau.html"),
            ("historique", "construire.py", "Observatoire_historique.html"),

        ]:
            directory = modules / module
            args = [sys.executable, "-X", "utf8", str(directory / script)]
            if previous is not None:
                args.append(str(previous))
            subprocess.run(args, cwd=directory, check=True)
            previous = directory / output
        model = Path(temp) / "modelisation"
        shutil.copytree(ROOT / "modelisation", model)
        for script in ["interface.py", "build.py"]:
            subprocess.run([sys.executable, "-X", "utf8", script, str(previous)],
                           cwd=model, check=True)
        catalogue = modules / "catalogue"
        final = Path(temp) / "index.html"
        subprocess.run([sys.executable, "-X", "utf8", str(catalogue / "construire.py"),
                        str(model / "index.html"), str(final)], cwd=catalogue, check=True)
        presented = Path(temp) / "observatoire.html"
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "interface" / "construire.py"),
                        str(final), str(presented)], check=True)
        presented.replace(ROOT / "index.html")
    print("Application disponible dans index.html")


if __name__ == "__main__":
    main()
