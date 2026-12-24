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
        tmp = Path(temp)
        shutil.copytree(ROOT / "data", tmp / "data")
        shutil.copytree(ROOT / "app", tmp / "app")
        shutil.copytree(ROOT / "src" / "modelisation", tmp / "src" / "modelisation")
        previous = None
        for module, script, output in [
            ("comparateur", "construire.py", "Observatoire.html"),
            ("reseau", "construire_reseau.py", "Observatoire_reseau.html"),
            ("historique", "construire.py", "Observatoire_historique.html"),
        ]:
            directory = tmp / "app" / module
            args = [sys.executable, "-X", "utf8", str(directory / script)]
            if previous is not None:
                args.append(str(previous))
            subprocess.run(args, cwd=directory, check=True)
            previous = directory / output
        model = tmp / "src" / "modelisation"
        for script in ["interface.py", "build.py"]:
            subprocess.run([sys.executable, "-X", "utf8", script, str(previous)],
                           cwd=model, check=True)
        catalogue = tmp / "app" / "catalogue"
        final = tmp / "index.html"
        subprocess.run([sys.executable, "-X", "utf8", str(catalogue / "construire.py"),
                        str(model / "index.html"), str(final)], cwd=catalogue, check=True)
        presented = tmp / "observatoire.html"
        subprocess.run([sys.executable, "-X", "utf8", str(tmp / "app" / "interface" / "construire.py"),
                        str(final), str(presented)], check=True)
        presented.replace(ROOT / "index.html")
    print("Application disponible dans index.html")


if __name__ == "__main__":
    main()
