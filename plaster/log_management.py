import os
import logging

class LogManager:
    """Keeps plaster.log from growing without bound.

    evaluate_and_rotate() is called after every wallpaper rotation and once
    at startup (see main.py) rather than running on its own timer —
    piggybacking on an event that already happens regularly is simpler than
    adding a second GLib timeout just for this.
    """

    def __init__(self, log_path: str, max_bytes: int = 1024 * 1024, target_bytes: int = 900 * 1024):
        self.log_path = log_path
        self.max_bytes = max_bytes        # trigger a trim once the log passes this size
        self.target_bytes = target_bytes  # trim back down to roughly this size

    def evaluate_and_rotate(self):
        """Drop the oldest lines off the log if it's grown past max_bytes."""
        if not os.path.exists(self.log_path):
            return

        try:
            current_size = os.path.getsize(self.log_path)

            if current_size > self.max_bytes:
                logging.info(f"Log size ({current_size} bytes) exceeds 1MB threshold. Initiating rotation.")

                with open(self.log_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = f.readlines()

                # drop from the front (oldest first) until we're back under target
                while lines and sum(len(line.encode('utf-8')) for line in lines) > self.target_bytes:
                    lines.pop(0)

                with open(self.log_path, 'w', encoding='utf-8') as f:
                    f.writelines(lines)

                logging.info(f"Log rotation complete. Trimmed down to approximately {sum(len(line.encode('utf-8')) for line in lines)} bytes.")

        except Exception as e:
            logging.error(f"Error during log rotation evaluation: {e}")
