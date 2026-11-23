"""Run the workspace checks and push the committed main branch."""

from pathlib import Path
import subprocess
import sys


def git_output(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def main():
    root = Path(__file__).resolve().parents[1]
    try:
        if git_output(root, "branch", "--show-current") != "main":
            print("GitHub'a göndermek için önce main dalına geçin.", file=sys.stderr)
            return 1

        if git_output(root, "status", "--porcelain"):
            print("Göndermeden önce çalışma alanı değişikliklerini inceleyip commit edin.", file=sys.stderr)
            return 1

        commit = git_output(root, "rev-parse", "HEAD")
        subprocess.run([sys.executable, "-m", "thesiscreator", "check"], cwd=root, check=True)
        if git_output(root, "rev-parse", "HEAD") != commit or git_output(root, "status", "--porcelain"):
            print("Çalışma alanı test sırasında değişti. Gönderme görevini yeniden çalıştırın.", file=sys.stderr)
            return 1
        return subprocess.call(["git", "push", "origin", f"{commit}:refs/heads/main"], cwd=root)
    except subprocess.CalledProcessError as error:
        if error.stderr:
            print(error.stderr.strip(), file=sys.stderr)
        return error.returncode
    except OSError as error:
        print(f"Gönderme görevi çalıştırılamadı: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
