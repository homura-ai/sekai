"""Exercise the pcloud: remote with stock rclone and a disposable alias."""
import tempfile

from rclone_folder import check


with tempfile.TemporaryDirectory() as directory:
    check("pcloud", directory)
