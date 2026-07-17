"""
Upload phobert_method3_best.pt lên Hugging Face Hub.

Chạy:
    python upload_model.py
"""

from huggingface_hub import HfApi, create_repo, login
import os

WRITE_TOKEN = os.environ.get("HF_TOKEN", "")  # set via: export HF_TOKEN=hf_xxx
REPO_ID     = "hiuS04/phobert-absa-method3"
PT_FILE     = os.path.join(os.path.dirname(__file__), "../../models/phobert_method3_best.pt")

def main():
    login(token=WRITE_TOKEN)
    print("Login OK")

    api = HfApi()
    print("User:", api.whoami()["name"])

    try:
        create_repo(REPO_ID, repo_type="model", exist_ok=True)
        print(f"Repo ready: https://huggingface.co/{REPO_ID}")
    except Exception as e:
        print(f"create_repo: {e}")

    pt_path = os.path.abspath(PT_FILE)
    if not os.path.exists(pt_path):
        print(f"ERROR: File not found: {pt_path}")
        return

    print(f"Uploading {pt_path} ...")
    api.upload_file(
        path_or_fileobj=pt_path,
        path_in_repo="phobert_method3_best.pt",
        repo_id=REPO_ID,
        repo_type="model",
    )
    print("Done!", f"https://huggingface.co/{REPO_ID}")

if __name__ == "__main__":
    main()
