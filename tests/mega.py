"""Exercise the mega: remote with stock rclone and a disposable alias."""
import tempfile

from rclone_folder import check


with tempfile.TemporaryDirectory() as directory:
    check("mega", directory)
